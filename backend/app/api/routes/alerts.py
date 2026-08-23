from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter

from app.agents.orchestrator import get_orchestrator
from app.core.config import get_settings
from app.services.ambee_client import AmbeeError
from app.utils.errors import ambee_error_to_http

router = APIRouter(prefix="/api/alerts", tags=["alerts"])


@router.get("")
async def get_alert(lat: float | None = None, lng: float | None = None):
    """Returns the current early warning (if any) for the given/default location."""
    settings = get_settings()
    lat = lat if lat is not None else settings.DEFAULT_LAT
    lng = lng if lng is not None else settings.DEFAULT_LNG

    orchestrator = get_orchestrator()
    try:
        result = await orchestrator.run(lat, lng)
    except AmbeeError as exc:
        raise ambee_error_to_http(exc) from exc

    warning = result.warning
    active = warning.severity in {"WATCH", "WARNING", "EMERGENCY"}

    return {
        "success": True,
        "data": {
            "active": active,
            "severity": warning.severity,
            "title": warning.title,
            "message": warning.message,
            "affected_area": warning.affected_area,
            "recommended_actions": warning.recommended_actions,
            "generated_at": datetime.now(timezone.utc).isoformat(),
        },
    }
