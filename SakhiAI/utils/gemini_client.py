"""
gemini_client.py
==================
Thin wrapper around Google's Gemini API, used by every agent in SakhiAI.
Centralising it here means:
  * the API key is read from the environment exactly once and validated
    with one friendly error message, instead of three different SDK
    stack traces showing up in three different agents;
  * the Gemini client object itself is created once and cached for the
    life of the Streamlit session (creating it is cheap, but caching is
    still good practice and avoids repeated env look-ups on every rerun);
  * JSON-mode parsing/error-handling logic isn't duplicated across agents.

Uses Google's current unified "google-genai" SDK (the legacy
"google-generativeai" package was deprecated in late 2025).
"""

import json

from config import GEMINI_API_KEY, GEMINI_MODEL


class GeminiClientError(Exception):
    """Raised whenever the Gemini API can't be reached or returns something unusable."""
    pass


def _cache_resource(fn):
    """
    Use Streamlit's cache_resource when running inside a Streamlit server,
    fall back to a plain module-level singleton otherwise (e.g. in the
    smoke-test or a CLI script where streamlit isn't imported).
    """
    try:
        import streamlit as st  # noqa: WPS433
        return st.cache_resource(show_spinner=False)(fn)
    except ModuleNotFoundError:
        _cache = {}
        def _cached(*args, **kwargs):
            if "value" not in _cache:
                _cache["value"] = fn(*args, **kwargs)
            return _cache["value"]
        return _cached


@_cache_resource
def _get_client():
    """
    Create (and cache) a single Gemini client for the app's lifetime.
    st.cache_resource means this only runs once per server process, not
    on every Streamlit rerun/page interaction.
    """
    try:
        from google import genai  # noqa: WPS433 - deferred so smoke tests don't need google-genai
    except ImportError as exc:
        raise GeminiClientError(
            "google-genai is not installed. Run: pip install google-genai"
        ) from exc

    if not GEMINI_API_KEY:
        raise GeminiClientError(
            "GEMINI_API_KEY is not set. Add it to a .env file in the project "
            "root (see .env.example) or export it as an environment variable, "
            "then restart the app. Get a free key at "
            "https://aistudio.google.com/apikey"
        )
    return genai.Client(api_key=GEMINI_API_KEY)


def generate_text(prompt: str, system_instruction: str = None, temperature: float = 0.7) -> str:
    """
    Free-form text generation. Used for product descriptions, WhatsApp
    copy, pricing advice, and the open-ended Voice Assistant chat --
    anywhere the output is meant to be read as natural prose.
    """
    client = _get_client()
    config = {"temperature": temperature}
    if system_instruction:
        config["system_instruction"] = system_instruction

    try:
        response = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=prompt,
            config=config,
        )
        return (response.text or "").strip()
    except GeminiClientError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise GeminiClientError(f"Gemini request failed: {exc}") from exc


def generate_json(prompt: str, json_schema: dict, system_instruction: str = None, temperature: float = 0.4) -> dict:
    """
    Structured generation with a guaranteed JSON shape.
    Used by the Research, Finance, and Content agents.
    """
    client = _get_client()
    config = {
        "temperature": temperature,
        "response_mime_type": "application/json",
        "response_json_schema": json_schema,
    }
    if system_instruction:
        config["system_instruction"] = system_instruction

    try:
        response = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=prompt,
            config=config,
        )
        raw_text = (response.text or "").strip()
        return json.loads(raw_text)
    except GeminiClientError:
        raise
    except json.JSONDecodeError as exc:
        raise GeminiClientError(
            "Gemini returned a response that wasn't valid JSON. Please try again."
        ) from exc
    except Exception as exc:  # noqa: BLE001
        raise GeminiClientError(f"Gemini request failed: {exc}") from exc
