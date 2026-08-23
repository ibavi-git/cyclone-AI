# Cyclone Intelligence & Disaster Response Platform — Backend

AI-powered FastAPI backend that fetches real tropical-cyclone data from the
**Ambee Natural Disaster API** and runs it through a chain of AI agents
(analysis → risk → warning → response) to produce disaster-response
intelligence for a frontend dashboard.

No cyclone/weather data is ever fabricated. If Ambee (or the LLM provider)
is unreachable or unconfigured, the API reports the exact upstream error —
it never fakes success.

## Architecture

```
Ambee API  →  AmbeeClient  →  Normalization (NormalizedCyclone)
                                    │
                                    ▼
                     CycloneIntelligenceOrchestrator
                                    │
        ┌───────────────┬──────────┴──────────┬────────────────┐
        ▼               ▼                     ▼                ▼
 Cyclone Analysis    Risk Agent          Warning Agent   Response Agent
     Agent          (deterministic         (grounded in    (operational
 (LLM-assisted        scoring +          analysis + risk)   plan, not an
   narrative)        LLM narrative)                        official order)
        └───────────────┴──────────┬──────────┴────────────────┘
                                    ▼
                     Unified CycloneIntelligenceResult
                                    │
                                    ▼
                    /api/dashboard, /api/analysis/cyclone, /api/alerts
```

- **`app/services/ambee_client.py`** — all Ambee HTTP concerns (auth,
  timeouts, retries, typed errors). No HTTP logic lives in the routes.
- **`app/services/cyclone_service.py`** — normalizes the raw Ambee payload
  into `NormalizedCyclone` and applies a simple in-memory TTL cache
  (~3 minutes) so the frontend doesn't hammer Ambee.
- **`app/services/llm_service.py`** — thin OpenAI-compatible chat-completions
  wrapper. Swap providers by changing `LLM_BASE_URL` / `LLM_MODEL` /
  `LLM_API_KEY` only.
- **`app/agents/`** — the four AI agents plus the orchestrator that chains
  them. Every agent has a deterministic, rule-based fallback so the API
  still works end-to-end even with no `LLM_API_KEY` configured (useful for
  local dev and for the automated tests, which never require a real key).
- **`app/api/routes/`** — FastAPI routers (`cyclone.py`, `analysis.py`,
  `alerts.py`).

## AI Agent Architecture

1. **Cyclone Analysis Agent** — intensity, movement, trend, forecast
   summary. The LLM only phrases a narrative from the real numbers handed
   to it; it never invents a numerical weather value. Deterministic
   fallback used if no LLM is configured or the call fails.
2. **Risk Agent** — `risk_score` (0–100) and `risk_level`
   (LOW/MODERATE/HIGH/EXTREME) are computed **deterministically** in Python
   from wind intensity, storm category, and proximity (current + forecast)
   to the target coordinates. The LLM, if configured, only writes the
   `reasoning` narrative explaining the already-computed score.
3. **Warning Agent** — drafts an early warning grounded only in the
   cyclone data and computed risk. Uses cautious, advisory language
   ("consider preparing evacuation resources") rather than issuing official
   mandatory evacuation orders.
4. **Emergency Response Agent** — turns analysis + risk + warning into an
   operational response plan (monitor coastal areas, prepare teams, inspect
   shelters, etc.) — explicitly framed as recommendations, not official
   government orders.

## Setup

```bash
cd backend
python -m venv .venv && source .venv/bin/activate   # optional but recommended
pip install -r requirements.txt
cp .env.example .env
# then fill in AMBEE_API_KEY (and optionally LLM_API_KEY / LLM_BASE_URL / LLM_MODEL)
```

### Environment variables

| Variable | Required | Description |
|---|---|---|
| `AMBEE_API_KEY` | Yes, for real data | Ambee Natural Disaster API key |
| `AMBEE_BASE_URL` | No | Defaults to `https://api.ambeedata.com` |
| `LLM_API_KEY` | No | Enables LLM-assisted narratives; without it, deterministic fallbacks are used |
| `LLM_BASE_URL` | No | OpenAI-compatible base URL, e.g. `https://api.openai.com/v1` |
| `LLM_MODEL` | No | Model name, e.g. `gpt-4o-mini` |
| `DEFAULT_LAT` / `DEFAULT_LNG` | No | Default location (India / Bay of Bengal: `13.0827, 80.2707`) |
| `CACHE_TTL_SECONDS` | No | In-memory cache TTL, default `180` |

## Running

```bash
uvicorn app.main:app --reload
```

Swagger docs: http://127.0.0.1:8000/docs

## API Endpoints

### Health
- `GET /health` — basic liveness
- `GET /health/ai` — whether the LLM provider is configured (no secrets exposed)
- `GET /health/ambee` — whether Ambee is configured

### Cyclone data
- `GET /api/cyclones?lat=&lng=` — raw Ambee response for a location
- `GET /api/cyclones/current?lat=&lng=` — normalized current cyclone info
- `GET /api/cyclones/raw?lat=&lng=` — raw Ambee response (debug), defaults available
- `GET /api/cyclones/track?lat=&lng=` — storm/current position/historical+forecast track (GeoJSON)
- `GET /api/cyclones/wind?lat=&lng=` — wind speed, gust speed, wind radii
- `GET /api/cyclones/cone?lat=&lng=` — GeoJSON-compatible error/uncertainty cone

### AI analysis
- `POST /api/analysis/cyclone` — `{ "lat": .., "lng": .. }` → full agent pipeline result
- `GET /api/dashboard?lat=&lng=` — single-request payload for the frontend (cyclone + track + forecast + wind + cone + risk + AI analysis + warning + response plan)
- `GET /api/alerts?lat=&lng=` — current early warning only

### Cache
- `GET /api/cache/status?lat=&lng=` — `{ "cached": bool, "age_seconds": number|null }`

All `lat`/`lng` query params default to the configured `DEFAULT_LAT`/`DEFAULT_LNG`
(India / Bay of Bengal) except `GET /api/cyclones`, which requires them explicitly.

### Error shape

```json
{
  "success": false,
  "error": { "code": "AMBEE_AUTH_ERROR", "message": "..." }
}
```

No API keys, authorization headers, or stack traces are ever included in
error responses.

## Testing

```bash
pytest
```

Tests use mocked HTTP clients and never require a real `AMBEE_API_KEY` or
`LLM_API_KEY`. Coverage includes: Ambee client success, auth failure,
timeout, connection error, invalid JSON, missing API key; normalization;
deterministic risk scoring; full agent orchestration; and the dashboard/API
endpoints via FastAPI's `TestClient`.

## Notes / scope

- In-memory caching only (no Redis) — fine for a single local dev process.
- No database yet, no Docker/Kubernetes — kept intentionally simple per
  project scope.
- Frontend is untouched; this is a backend-only rebuild.

### ML risk model integration

The Random Forest artifact at `ml/risk_model.joblib` is loaded from a path
relative to `app/agents/ml_risk_agent.py`, so it works regardless of whether
Uvicorn is launched from `backend/` or the repository root. The dashboard risk
block includes `category`, `confidence`, and `source` in addition to the
existing `risk_score` and `risk_level` fields.

The model was trained on seven IBTrACS features: `USA_WIND`, `USA_PRES`,
`LAT`, `LON`, `DIST2LAND`, `STORM_SPEED`, and `STORM_DIR`. Ambee currently
provides measured wind, pressure, and position fields when present. Storm
direction is derived from the last two normalized track fixes, and Ambee's
movement speed is converted from kph to knots when its unit is known. The
live Ambee payload does not currently provide a verified coastline distance,
so `DIST2LAND` remains unavailable unless Ambee supplies it. In that case the
service does not pass a fabricated value to the model: it returns the
deterministic fallback with `source: "fallback_missing_features"` and lists
the missing feature names. The same fallback is used for the no-active-data
case. Direct model predictions report `source: "ml"` and a probability-based
confidence value.
