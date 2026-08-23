# Cyclone AI — Disaster Intelligence Platform

An AI-assisted dashboard for tracking tropical cyclones in the Indian Ocean / Arabian Sea, assessing risk, and generating disaster-response guidance. Built for Smart India Hackathon.

```
cyclone-ai/
├── backend/     FastAPI service — fetches cyclone data, runs the AI agent chain
└── frontend/    React + Vite dashboard — map, risk gauge, alerts, AI chat
```

## Architecture

```
Ambee Natural Disaster API
        │
        ▼
  AmbeeClient  →  Normalization (NormalizedCyclone)
        │
        ▼
CycloneIntelligenceOrchestrator
        │
   ┌────┴────┬────────────┬─────────────┐
   ▼         ▼             ▼             ▼
Analysis   Risk Agent   Warning Agent  Response Agent
 Agent    (deterministic  (grounded in   (operational
(LLM-      scoring, LLM   analysis+risk)  action plan)
narrative) narrative)
   └────┴────┬────────────┴─────────────┘
              ▼
   Unified CycloneIntelligenceResult
              │
              ▼
   /api/dashboard → React frontend
```

- **No data is ever fabricated.** If Ambee has no active cyclone, or the LLM isn't configured, the API and UI say so explicitly rather than inventing numbers.
- **Risk scoring is currently deterministic**, not ML — see [Known Limitations](#known-limitations) below.

## Prerequisites

- Python 3.11+
- Node.js 18+
- An [Ambee Natural Disaster API](https://www.getambee.com/) key (free tier available)
- (Optional) A Gemini or OpenAI-compatible API key for AI-generated narratives/chat

## Setup

### 1. Backend

```bash
cd backend
python -m venv venv
source venv/bin/activate      # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
# edit .env and add AMBEE_API_KEY (required), GEMINI_API_KEY (optional)
uvicorn app.main:app --reload --port 8000
```

Verify it's up: open `http://localhost:8000/health` — you should see `{"status": "ok", ...}`.

### 2. Frontend

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. Vite's dev server is already configured (`vite.config.js`) to proxy `/api/*` to `http://localhost:8000`, so no `.env` is needed on the frontend for local dev.

> **Both servers must be running.** If the backend isn't up, the dashboard will show `Unexpected token '<', "<!doctype..."` in the console — that's Vite's dev-server error page being returned instead of JSON, not an app bug.

## Environment Variables (`backend/.env`)

| Variable | Required | Description |
|---|---|---|
| `AMBEE_API_KEY` | Yes | Powers all live cyclone data |
| `LLM_API_KEY` / `GEMINI_API_KEY` | No | Enables AI narrative + chat; falls back to rule-based text if unset |
| `DEFAULT_LAT` / `DEFAULT_LNG` | No | Default monitoring point (defaults to Bay of Bengal) |
| `CACHE_TTL_SECONDS` | No | How long Ambee responses are cached (default 180s) |

## Known Limitations

- **"No Active Cyclone" is expected**, not broken — it means Ambee currently reports no storm near the monitored coordinates. Consider adding a historical-replay mode so the dashboard has something to show between live events.
- **Risk scoring is a hand-tuned formula** (`backend/app/agents/risk_agent.py`), not a trained model — `requirements.txt` has no ML libraries yet. To make this genuinely AI/ML for the problem statement, the fastest path is training a small classifier (Random Forest / scikit-learn) on the public [IBTrACS](https://www.ncdc.noaa.gov/ibtracs/) historical cyclone dataset and using it to replace or augment `compute_deterministic_risk()`.
- The shipped `backend/venv/` folder is a Windows-built virtual environment — it's excluded via `.gitignore` and shouldn't be committed or reused on other machines; always create a fresh venv per the setup steps above.

## Running Tests

```bash
cd backend
pytest
```

## License

Internal hackathon project — no license specified.