"""
config.py
==========
Central place for every environment variable, file path, and tunable
constant used across SakhiAI.

Priority order for secrets:
  1. Real environment variables (set by the OS / deployment platform)
  2. .env file in the project root (local development)
  3. Streamlit st.secrets (Streamlit Cloud deployment)
"""

import os
from dotenv import load_dotenv

# Load .env file for local development (no-op if file doesn't exist)
load_dotenv()

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
DB_PATH  = os.path.join(DATA_DIR, "sakhiai.db")
SCHEMA_PATH = os.path.join(BASE_DIR, "database", "schema.sql")
STYLE_PATH  = os.path.join(BASE_DIR, "assets", "style.css")

os.makedirs(DATA_DIR, exist_ok=True)


def _read_secret(key: str, default: str = "") -> str:
    """
    Read a secret from env vars first, then fall back to st.secrets
    (available on Streamlit Cloud). Returns `default` if neither is set.
    """
    val = os.environ.get(key)
    if val:
        return val
    try:
        import streamlit as st       # noqa: WPS433 — lazy import
        return st.secrets.get(key, default)
    except Exception:                # no streamlit, or secret not set
        return default


# ---------------------------------------------------------------------------
# Gemini API
# ---------------------------------------------------------------------------
GEMINI_API_KEY = _read_secret("GEMINI_API_KEY") or _read_secret("GOOGLE_API_KEY")
GEMINI_MODEL   = _read_secret("GEMINI_MODEL", "gemini-3.5-flash")

# ---------------------------------------------------------------------------
# Whisper
# ---------------------------------------------------------------------------
WHISPER_MODEL_SIZE = _read_secret("WHISPER_MODEL_SIZE", "base")

# ---------------------------------------------------------------------------
# App constants
# ---------------------------------------------------------------------------
APP_NAME    = "SakhiAI"
APP_TAGLINE = "Your voice-powered AI co-founder for building Bharat's next micro-business."
