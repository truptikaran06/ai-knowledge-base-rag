import json
from app.core.config import settings
from app.services.prompts import ANSWER_SYSTEM


def _client():
    """
    Returns OpenAI client if API key is configured correctly.
    Otherwise returns None (graceful fallback).
    """
    key = settings.OPENAI_API_KEY
    if not key or key.startswith("your_"):
        return None

    from openai import OpenAI
    return OpenAI(api_key=key)


def chat_text(user_prompt: str, system_prompt: str = ANSWER_SYSTEM) -> str:
    """
    Returns LLM-generated text.
    Falls back gracefully if OpenAI is not available.
    """
    client = _client()
    if client is None:
        return (
            "LLM is not configured (OPENAI_API_KEY missing or invalid). "
            "Document ingestion and retrieval are working. "
            "Please set a valid OPENAI_API_KEY to enable answer generation."
        )

    try:
        resp = client.chat.completions.create(
            model=settings.CHAT_MODEL,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.2,
        )
        return (resp.choices[0].message.content or "").strip()

    except Exception as e:
        # Safety net: never crash query endpoint
        return f"LLM request failed: {str(e)}"


def chat_json(user_prompt: str) -> dict:
    """
    Best-effort strict JSON output.
    If model wraps JSON with extra text, extracts the first {...} block.
    Falls back safely instead of crashing.
    """
    text = chat_text(user_prompt)

    # If fallback text returned, surface it clearly
    if not text.strip().startswith("{"):
        return {
            "error": "LLM unavailable or returned non-JSON output",
            "raw_output": text,
        }

    try:
        return json.loads(text)

    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end != -1 and end > start:
            try:
                return json.loads(text[start:end + 1])
            except json.JSONDecodeError:
                pass

        # Final safe fallback
        return {
            "error": "Failed to parse JSON from LLM response",
            "raw_output": text,
        }
