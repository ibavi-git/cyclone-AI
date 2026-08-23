from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter
from pydantic import BaseModel

from app.agents.orchestrator import get_orchestrator
from app.core.config import get_settings
from app.services.ambee_client import AmbeeError
from app.services.cyclone_service import get_cyclone_service
from app.services.geospatial_service import normalize_cone_to_geojson, track_to_geojson
from app.utils.errors import ambee_error_to_http

router = APIRouter(prefix="/api", tags=["analysis"])


class AnalysisRequest(BaseModel):
    lat: float
    lng: float


class AssistantRequest(BaseModel):
    question: str
    context: dict = {}


@router.post("/analysis/cyclone")
async def analyze_cyclone(payload: AnalysisRequest):
    orchestrator = get_orchestrator()
    try:
        result = await orchestrator.run(payload.lat, payload.lng)
    except AmbeeError as exc:
        raise ambee_error_to_http(exc) from exc
    return {"success": True, "data": result.model_dump()}


@router.get("/dashboard")
async def dashboard(lat: float | None = None, lng: float | None = None):
    """Single-request endpoint that returns everything the frontend needs."""
    from app.core.config import get_settings

    settings = get_settings()
    lat = lat if lat is not None else settings.DEFAULT_LAT
    lng = lng if lng is not None else settings.DEFAULT_LNG

    cyclone_service = get_cyclone_service()
    orchestrator = get_orchestrator()

    try:
        cyclone = await cyclone_service.get_normalized(lat, lng)
        intelligence = await orchestrator.run_from_cyclone(cyclone)
    except AmbeeError as exc:
        raise ambee_error_to_http(exc) from exc

    return {
        "success": True,
        "data": {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "cyclone": cyclone.model_dump(exclude={"raw"}),
            "track": track_to_geojson(cyclone.track),
            "forecast": track_to_geojson(cyclone.forecast),
            "wind": {
                "kph": cyclone.wind.kph,
                "kts": cyclone.wind.kts,
                "mph": cyclone.wind.mph,
                "gust_kph": cyclone.wind.gust_kph,
                "wind_radii": cyclone.wind_radii,
            },
            "error_cone": normalize_cone_to_geojson(cyclone.error_cone),
            "risk": intelligence.risk.model_dump(),
            "ai_analysis": intelligence.analysis.model_dump(),
            "warning": intelligence.warning.model_dump(),
            "response_plan": intelligence.response_plan.model_dump(),
        },
    }


async def _intelligence(lat: float | None, lng: float | None):
    settings = get_settings()
    lat = lat if lat is not None else settings.DEFAULT_LAT
    lng = lng if lng is not None else settings.DEFAULT_LNG
    try:
        return await get_orchestrator().run(lat, lng)
    except AmbeeError as exc:
        raise ambee_error_to_http(exc) from exc


@router.get("/cyclone")
async def cyclone_summary(lat: float | None = None, lng: float | None = None):
    result = await _intelligence(lat, lng)
    return {"success": True, "data": result.cyclone}


@router.get("/risk")
async def risk_summary(lat: float | None = None, lng: float | None = None):
    result = await _intelligence(lat, lng)
    return {"success": True, "data": result.risk.model_dump()}


@router.get("/impact")
async def impact_summary(lat: float | None = None, lng: float | None = None):
    result = await _intelligence(lat, lng)
    return {"success": True, "data": result.response_plan.model_dump()}


@router.post("/assistant")
async def assistant(payload: AssistantRequest):
    risk_level = payload.context.get("risk_level", "LOW")
    wind_kph = payload.context.get("wind_kph")
    wind_text = f" Current wind is {wind_kph} kph." if wind_kph is not None else ""
    return {
        "success": True,
        "answer": f"Current assessed risk is {risk_level}.{wind_text} Follow official emergency guidance and monitor new alerts.",
        "ai_powered": False,
    }


@router.get("/cache/status")
async def cache_status(lat: float | None = None, lng: float | None = None):
    from app.core.config import get_settings

    settings = get_settings()
    lat = lat if lat is not None else settings.DEFAULT_LAT
    lng = lng if lng is not None else settings.DEFAULT_LNG
    service = get_cyclone_service()
    return {"success": True, "data": service.cache_status(lat, lng)}
