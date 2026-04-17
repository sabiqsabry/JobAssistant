# JobAssistant Pro

JobAssistant Pro is a self-hosted web app that helps users speed up job applications with one workflow:

1. Upload a main CV (PDF)
2. Discover 10-20 relevant jobs
3. Generate tailored CV + cover letter per job
4. Run guided browser automation for application pages (manual final submit)

## Core Features

- CV upload and text extraction (`.pdf`)
- Role inference from CV content
- Job sourcing via public APIs (Remotive + Arbeitnow)
- Relevance scoring + keyword gap analysis
- Tailored CV generation per job (`.md` + optional `.pdf`)
- Cover letter generation per job (`.md` + optional `.pdf`)
- Jobs export (`jobs.csv`) + full session manifest (`manifest.json`)
- Guided apply automation with Playwright:
  - `open_only` mode
  - `autofill` mode for common fields + CV upload
  - never presses final submit

## Safety and Compliance

- The app is designed as human-in-the-loop.
- Final submission is always manual.
- It does not bypass CAPTCHA, MFA, or site anti-bot protections.
- Use responsibly and follow each platform's Terms of Service.

## Stack

- FastAPI backend
- Jinja2 + vanilla JS frontend
- Playwright for guided browser automation
- ReportLab for PDF export

## Project Structure

```text
app/
  main.py
  models.py
  config.py
  services/
  static/
  templates/
data/
  uploads/      # ignored in git
  outputs/      # ignored in git
CV/             # local-only CV folder (ignored, except .gitkeep)
```

## Quick Start

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload
```

Open: [http://127.0.0.1:8000](http://127.0.0.1:8000)

## Playwright Setup (Required for Guided Apply)

```bash
source .venv/bin/activate
python -m playwright install chromium
```

## Environment Variables

Set in `.env` (never commit this file):

- `OPENAI_API_KEY`
- `OPENAI_MODEL` (default: `gpt-4.1-mini`)
- `OPENAI_BASE_URL` (default: `https://api.openai.com/v1`)

If no API key is supplied, the app still runs with fallback non-AI templates.

## API Endpoints

- `POST /api/upload-cv`
- `GET /api/cv/{cv_id}`
- `POST /api/run-session`
- `GET /api/session/{session_id}`
- `POST /api/run-guided-apply`
- `GET /files/{session_id}/{filename}`
- `GET /api/health`

## Privacy Defaults

This repository is configured to avoid committing personal or sensitive local data:

- `.env` is ignored
- `CV/` contents are ignored
- `data/uploads/*` and `data/outputs/*` are ignored
- local virtual environments and temp artifacts are ignored

## Roadmap Ideas

- Multi-user login and profile memory
- Application tracker board (Applied/Interview/Offer)
- Interview prep generation from selected jobs
- ATS score simulation and improvement suggestions
- Email digests for new matching roles
