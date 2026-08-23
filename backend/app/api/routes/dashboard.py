"""
New route surface matching the Cyclone AI Disaster Intelligence Dashboard
contract:

  GET  /api/dashboard
  GET  /api/cyclone
  GET  /api/risk
  GET  /api/impact
  GET  /api/alerts
  POST /api/assistant

These are additive - they sit alongside the existing /api/cyclones/*,
/api/analysis/cyclone, and /api/alerts (legacy single-warning shape) routes
already in the app, which remain untouched for backward compatibility.
"""
from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel

from app.agents.assistant_agent import ask_cyclone_ai
from app.agents.supervisor_agent import get_supervisor
from app.core.config import get_settings
from app.services.ambee_client import AmbeeError
from app.services.llm_service import get_llm_service
from app.utils.errors import ambee_error_to_http

router = APIRouter(prefix="/api", tags=["dashboard"])


def _default_coords(lat: float | None, lng: float | None) -> tuple[float, float]:
    settings = get_settings()
    return (
        lat if lat is not None else settings.DEFAULT_LAT,
        lng if lng is not None else settings.DEFAULT_LNG,
    )


@router.get("/dashboard")
async def dashboard(lat: float | None = None, lng: float | None = None):
    """Single normalized object for the frontend dashboard."""
    lat, lng = _default_coords(lat, lng)
    supervisor = get_supervisor()
    try:
        data = await supervisor.run_dashboard(lat, lng)
    except AmbeeError as exc:
        raise ambee_error_to_http(exc) from exc
    return data


@router.get("/cyclone")
async def cyclone(lat: float | None = None, lng: float | None = None):
    lat, lng = _default_coords(lat, lng)
    supervisor = get_supervisor()
    try:
        c = await supervisor.get_cyclone(lat, lng)
    except AmbeeError as exc:
        raise ambee_error_to_http(exc) from exc
    return c.model_dump(exclude={"raw"})


@router.get("/risk")
async def risk(lat: float | None = None, lng: float | None = None):
    lat, lng = _default_coords(lat, lng)
    supervisor = get_supervisor()
    try:
        data = await supervisor.run_dashboard(lat, lng)
    except AmbeeError as exc:
        raise ambee_error_to_http(exc) from exc
    return data["risk"]


@router.get("/impact")
async def impact(lat: float | None = None, lng: float | None = None):
    lat, lng = _default_coords(lat, lng)
    supervisor = get_supervisor()
    try:
        data = await supervisor.run_dashboard(lat, lng)
    except AmbeeError as exc:
        raise ambee_error_to_http(exc) from exc
    return data["impact"]


@router.get("/alerts")
async def alerts(lat: float | None = None, lng: float | None = None):
    """NOTE: overrides the legacy single-warning /api/alerts shape with the
    structured list shape used by the dashboard contract."""
    lat, lng = _default_coords(lat, lng)
    supervisor = get_supervisor()
    try:
        data = await supervisor.run_dashboard(lat, lng)
    except AmbeeError as exc:
        raise ambee_error_to_http(exc) from exc
    return {"alerts": data["alerts"], "count": len(data["alerts"])}


@router.get("/forecast")
async def forecast(lat: float | None = None, lng: float | None = None):
    """ML-powered wind/risk forecast + predicted affected areas, with a
    labeled trend-based fallback when no model is loaded."""
    lat, lng = _default_coords(lat, lng)
    supervisor = get_supervisor()
    try:
        data = await supervisor.run_dashboard(lat, lng)
    except AmbeeError as exc:
        raise ambee_error_to_http(exc) from exc
    return data["ml_forecast"]


class AssistantRequest(BaseModel):
    question: str
    lat: float | None = None
    lng: float | None = None


@router.post("/assistant")
async def assistant(payload: AssistantRequest):
    lat, lng = _default_coords(payload.lat, payload.lng)
    supervisor = get_supervisor()
    llm = get_llm_service()
    try:
        context = await supervisor.run_dashboard(lat, lng)
    except AmbeeError as exc:
        raise ambee_error_to_http(exc) from exc

    result = await ask_cyclone_ai(payload.question, context, llm)
    return result
