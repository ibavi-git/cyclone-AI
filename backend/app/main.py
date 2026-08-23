from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import alerts, analysis, cyclone
from app.core.config import get_settings
from app.core.logging import get_logger, setup_logging
from app.services.ambee_client import AmbeeError

setup_logging()
logger = get_logger(__name__)

app = FastAPI(
    title="Cyclone Intelligence & Disaster Response Platform - Backend",
    description=(
        "AI-powered backend that fetches real tropical-cyclone data from the Ambee "
        "Natural Disaster API and runs it through a chain of AI agents (analysis, "
        "risk, warning, response) to produce disaster-response intelligence."
    ),
    version="1.0.0",
)

# CORS - open by default for local frontend development; tighten in production.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(AmbeeError)
async def ambee_error_handler(request, exc: AmbeeError):
    return JSONResponse(
        status_code=exc.status_code,
        content={"success": False, "error": {"code": exc.code, "message": exc.message}},
    )


app.include_router(cyclone.router)
app.include_router(analysis.router)
app.include_router(alerts.router)


@app.get("/health")
async def health():
    return {"status": "ok", "service": "cyclone-intelligence-backend"}


@app.get("/health/ai")
async def health_ai():
    settings = get_settings()
    return {
        "status": "ok" if settings.llm_configured else "not_configured",
        "llm_base_url": settings.LLM_BASE_URL if settings.llm_configured else None,
        "llm_model": settings.LLM_MODEL if settings.llm_configured else None,
    }


@app.get("/health/ambee")
async def health_ambee():
    settings = get_settings()
    return {
        "status": "ok" if settings.ambee_configured else "not_configured",
        "base_url": settings.AMBEE_BASE_URL,
    }
