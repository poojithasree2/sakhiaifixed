# 🪔 SakhiAI — Your Voice-Powered AI Co-founder

> **"Sakhi"** means a trusted woman companion in Hindi.  
> SakhiAI is an AI co-founder that helps women entrepreneurs across Bharat start and grow micro-businesses — through voice, in their language, at their pace.

---

## The Problem

Women entrepreneurs in Bharat's Tier-2/3 cities and rural towns are full of ideas and hard work, but they lack access to:

- **Business guidance** — what should I sell? Is this idea realistic?
- **Financial planning** — how much will it cost to start? Am I pricing this right?
- **Marketing expertise** — how do I write a product post for WhatsApp or Instagram?

They can't afford consultants. Most business tools assume English fluency, laptop access, and MBA-level vocabulary. **SakhiAI closes that gap.**

---

## Features

| Feature | What it does |
|---|---|
| 🎙️ **Voice Input** | Record a voice note anywhere in the app; Whisper transcribes it locally (no audio sent to any cloud) |
| 🔍 **Research Agent** | Get 3–5 realistic business ideas suited to your budget + trending products to sell right now |
| 💰 **Finance Agent** | Startup cost estimator + exact profit-margin calculator with AI pricing advice |
| ✍️ **Content Agent** | Generate product titles, descriptions, and ready-to-forward WhatsApp messages |
| 💾 **Business Memory** | SQLite stores your profile, budget, and every idea/calculation across sessions |
| 📊 **Health Dashboard** | A 100-point Business Health Score shows how complete your plan is and what to do next |
| 🎨 **Custom UI** | Warm festive design system (marigold, sindoor rose, deep plum) — feels like Bharat, not a generic SaaS |

---

## Project Structure

```
SakhiAI/
├── app.py                  ← Streamlit entry point (all pages wired here)
├── config.py               ← Environment variables, paths, constants
├── requirements.txt
├── test_smoke.py           ← Runs 28 checks without needing an API key
├── .env.example            ← Copy to .env and add your Gemini key
├── .gitignore
│
├── agents/                 ← The three AI specialists
│   ├── __init__.py
│   ├── research_agent.py   ← Business ideas + trending products (Gemini JSON mode)
│   ├── finance_agent.py    ← Cost estimator + margin calculator
│   └── content_agent.py    ← Titles, descriptions, WhatsApp copy
│
├── database/
│   ├── __init__.py
│   ├── schema.sql          ← 5-table SQLite schema (Business Memory)
│   └── db_manager.py       ← All CRUD — no ORM, plain sqlite3
│
├── utils/
│   ├── __init__.py
│   ├── gemini_client.py    ← Gemini API wrapper (text + structured JSON)
│   ├── voice_input.py      ← st.audio_input → Whisper → text
│   └── health_score.py     ← Pure-Python Business Health Score calculator
│
├── assets/
│   └── style.css           ← Full custom design system (CSS variables + components)
│
└── data/
    └── sakhiai.db          ← Created automatically on first run (in .gitignore)
```

---

## Quick Start

### 1. Prerequisites

| Requirement | Version | Notes |
|---|---|---|
| Python | 3.10+ | 3.11 or 3.12 recommended |
| ffmpeg | any recent | Required by Whisper for audio decoding |
| Gemini API key | — | Free at [aistudio.google.com/apikey](https://aistudio.google.com/apikey) |

**Install ffmpeg:**
```bash
# macOS
brew install ffmpeg

# Ubuntu / Debian
sudo apt install ffmpeg

# Windows — download from https://ffmpeg.org/download.html and add to PATH
```

### 2. Clone & set up a virtual environment

```bash
git clone https://github.com/your-username/SakhiAI.git
cd SakhiAI

python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

> **Slow first install?** PyTorch (required by Whisper) is ~800 MB. This is a one-time download.  
> If you don't need voice input, you can skip Whisper and Torch — the app still works fully with text input everywhere.

### 4. Add your Gemini API key

```bash
cp .env.example .env
# Open .env in any editor and paste your key:
#   GEMINI_API_KEY=AIza...
```

### 5. Verify the setup (no API key needed)

```bash
python test_smoke.py
```

You should see **28 ✅ PASS** lines and exit code 0.

### 6. Run the app

```bash
streamlit run app.py
```

Open [http://localhost:8501](http://localhost:8501) — the onboarding screen will appear.

---

## First-time walkthrough

1. **Create your profile** — enter your name, city, budget, and experience level. This becomes your "Business Memory".
2. **Home page** — see your Business Health Score (starts at 0) and quick-action buttons.
3. **Research Agent** → type or speak your interests → click *Suggest business ideas*.
4. **Finance Agent** → paste the idea you liked → click *Estimate startup cost*. Then try the margin calculator.
5. **Content Agent** → enter a product name → generate a WhatsApp message.
6. **Health Dashboard** → your score has gone up. See the breakdown and what to do next.
7. **Voice Assistant** → try asking: *"What's a good price for homemade achar?"*

---

## Architecture decisions

### Why SQLite, not Postgres?
SakhiAI's target user runs this on a ₹15,000 Android phone via Termux or a low-end laptop. SQLite needs zero infrastructure, zero configuration, and works offline. It's a deliberate choice, not a shortcut.

### Why Whisper locally, not a cloud STT API?
Voice is personal and often in a mix of Hindi + English. Running Whisper on-device means (a) no audio ever leaves the user's machine and (b) the app works in a village with intermittent internet after the model is downloaded once.

### Why `google-genai` (unified SDK)?
Google deprecated `google-generativeai` in late 2025 and consolidated everything into `google-genai`. The new SDK supports structured JSON output natively via `response_json_schema`, which the agents use to get guaranteed-shape responses instead of parsing free text.

### Why structured JSON output in agents?
Every Research and Finance agent call uses Gemini's JSON mode (`response_mime_type: application/json` + `response_json_schema`). This means the UI can render idea cards, cost tables, and metric tiles from reliable structured data rather than fragile regex on free text.

### Why no Pydantic?
Keeping dependencies minimal for a hackathon MVP. JSON Schemas are plain dicts; the sqlite3 standard library handles all DB access. Both are readable by a judge who hasn't seen the codebase before.

---

## Environment variables

| Variable | Required | Default | Description |
|---|---|---|---|
| `GEMINI_API_KEY` | ✅ Yes | — | Your Google Gemini API key |
| `GEMINI_MODEL` | No | `gemini-3.5-flash` | Model to use |
| `WHISPER_MODEL_SIZE` | No | `base` | Whisper size: `tiny` / `base` / `small` / `medium` |

---

## Roadmap (post-hackathon)

- [ ] **Hindi / regional language UI** — translate the full UI using Gemini's translation capability
- [ ] **WhatsApp Business API integration** — send the generated message directly from the app
- [ ] **Product image generation** — Imagen 3 for creating product photos from a description
- [ ] **Government scheme matcher** — surface relevant MSME, Mudra Loan, and state schemes
- [ ] **Offline-first PWA** — package as an Android app via Kivy or Flutter + Python backend
- [ ] **Multi-user / group mode** — SHG (Self Help Group) coordinator view

---

## License

MIT — free to use, fork, and build on.

---

*Built with ❤️ for the women who are Bharat's next entrepreneurs.*
