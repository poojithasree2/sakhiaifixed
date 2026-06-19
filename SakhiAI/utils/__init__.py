"""
utils — shared helpers: Gemini client, voice input, health score.

Imports are intentionally lazy here: voice_input imports streamlit at
module level (needed for st.audio_input), so importing utils in a
non-Streamlit context (e.g. test_smoke.py) should not pull in that
module automatically.  Callers import the submodule they need directly:

    from utils.health_score import compute_health_score
    from utils.voice_input import voice_input_widget   # only in Streamlit app
"""
