"""
voice_input.py
================
Handles browser microphone capture (via Streamlit's native st.audio_input
widget) and transcription using OpenAI's Whisper model, running fully
locally — no audio is sent to any third-party speech API.

Whisper (and its dependency, PyTorch) is intentionally imported *inside*
the loader function rather than at module level. That keeps the rest of
SakhiAI fully usable — including the text-only fallback everywhere a
voice input is offered — even on a machine where Whisper/ffmpeg isn't
installed yet, instead of crashing the whole app at startup.
"""

import hashlib
import os
import tempfile

import streamlit as st

from config import WHISPER_MODEL_SIZE


class VoiceInputError(Exception):
    """Raised when audio can't be transcribed (missing deps, missing ffmpeg, bad audio, etc.)."""
    pass


@st.cache_resource(show_spinner=False)
def _load_whisper_model():
    """Load the Whisper model once per server process and cache it."""
    try:
        import whisper  # noqa: WPS433 - deliberately deferred, see module docstring
    except ImportError as exc:
        raise VoiceInputError(
            "openai-whisper isn't installed. Run `pip install openai-whisper` "
            "(and make sure ffmpeg is installed on your system) to enable "
            "voice input. You can still use the text inputs everywhere."
        ) from exc

    try:
        return whisper.load_model(WHISPER_MODEL_SIZE)
    except Exception as exc:  # noqa: BLE001
        raise VoiceInputError(
            f"Could not load the Whisper '{WHISPER_MODEL_SIZE}' model: {exc}"
        ) from exc


def transcribe_audio(audio_file) -> str:
    """
    Transcribe an audio recording to text.

    Parameters
    ----------
    audio_file : the UploadedFile-like object returned by st.audio_input
                 (has .getvalue() returning raw WAV bytes), or None.

    Returns
    -------
    The transcribed text, or "" if there was nothing to transcribe.
    Raises VoiceInputError on any failure so the caller can show a clear
    message instead of a raw traceback.
    """
    if audio_file is None:
        return ""

    model = _load_whisper_model()

    # Whisper's transcribe() needs a file path, so we briefly persist the
    # in-memory recording to a temp .wav file and clean it up afterwards.
    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".wav") as tmp_file:
            tmp_file.write(audio_file.getvalue())
            tmp_path = tmp_file.name

        # fp16=False avoids a noisy "FP16 not supported on CPU" warning on
        # machines without a CUDA GPU, which is the common hackathon laptop case.
        result = model.transcribe(tmp_path, fp16=False)
        return (result.get("text") or "").strip()
    except Exception as exc:  # noqa: BLE001
        raise VoiceInputError(f"Transcription failed: {exc}") from exc
    finally:
        if tmp_path and os.path.exists(tmp_path):
            os.remove(tmp_path)


def voice_input_widget(label: str, key: str) -> str:
    """
    Render a microphone recorder widget and transcribe on submit.

    This is the building block used on every page that supports voice
    input (Voice Assistant, Research Agent, Content Agent, etc.) so the
    mic → temp file → Whisper → text flow only needs to be written once.

    Important: st.audio_input keeps returning the SAME recording on every
    Streamlit rerun until the user records a new clip or clears it. We
    therefore hash each recording and remember the last hash we already
    transcribed for this widget `key`, so a single voice note doesn't get
    silently re-submitted on every later rerun (e.g. when the user later
    types a message instead).

    Returns the transcribed text the first time a *new* recording is
    detected, or "" otherwise (nothing recorded yet, or already handled).
    """
    audio = st.audio_input(label, key=key)
    if audio is None:
        return ""

    audio_bytes = audio.getvalue()
    audio_hash = hashlib.md5(audio_bytes).hexdigest()
    last_hash_key = f"_voice_last_hash::{key}"

    if st.session_state.get(last_hash_key) == audio_hash:
        return ""  # this exact recording was already transcribed/handled

    with st.spinner("Listening and transcribing your voice note..."):
        try:
            text = transcribe_audio(audio)
        except VoiceInputError as exc:
            st.error(str(exc))
            return ""

    st.session_state[last_hash_key] = audio_hash

    if text:
        st.success(f'Heard: "{text}"')
    else:
        st.warning("Couldn't catch that clearly — please try again, or type instead.")
    return text
