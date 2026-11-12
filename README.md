# Autonomous AI Animal Story YouTube Business

A complete, zero-budget (`₹0`), production-oriented autonomous AI YouTube Shorts studio that generates original animated animal stories in English and Hindi, renders 1080×1920 vertical videos locally, creates thumbnails & SEO metadata, uploads to YouTube via OAuth 2.0, analyzes audience retention, and improves future stories automatically.

## Strict Zero-Budget Strategy (`₹0` API Spend)

- `ZERO_BUDGET_MODE=true` and `PAID_APIS_ENABLED=false` are enforced by `backend/cost_manager.py`.
- Paid APIs (e.g., Google Veo / paid video APIs) are blocked at runtime and never silently invoked.
- **Free Providers Used**:
  - **Story LLM**: Local **Ollama** (`llama3.2`) → Optional **Google Gemini Free Tier** (quota-capped) → Guaranteed offline **Local Story Grammar Synthesizer**.
  - **Animation/Video**: **Blender 3D** (when installed) → Guaranteed local **Procedural 2.5D Vector Animation Engine** (Pillow + OpenCV + FFmpeg, 1080×1920, 24 FPS, H.264).
  - **Voices**: **Piper TTS** (if installed) → **Edge TTS** (free neural Hindi/English) → **macOS `say`** → Guaranteed offline **Procedural Formant Synth**.
  - **Music & SFX**: Original royalty-free WAV synthesizer (`assets/music/`, `assets/sound_effects/`).
  - **YouTube**: Official **YouTube Data API v3** & **YouTube Analytics API v2** (free 10,000 units/day quota).
  - **Database & Scheduler**: **SQLite** + **SQLAlchemy** + **APScheduler**.

## Quick Start

```bash
cd animal_story_business
cp .env.example .env
.venv/bin/uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000` in your browser! (Or run `cd frontend && npm run dev` for Vite hot-reload on port `5173`).

## YouTube OAuth 2.0 Setup

1. Go to [Google Cloud Console](https://console.cloud.google.com/) and create a free project.
2. Enable **YouTube Data API v3** and **YouTube Analytics API**.
3. Create **OAuth 2.0 Client ID** (Web application) with redirect URI `http://127.0.0.1:8000/api/youtube/oauth/callback`.
4. Download the JSON file and save it as `animal_story_business/database/client_secrets.json`.
5. In the Dashboard → **Automation** tab, click **Connect YouTube OAuth 2.0**.

## Running Tests

```bash
cd animal_story_business
.venv/bin/pytest -v
```
