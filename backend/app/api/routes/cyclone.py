from __future__ import annotations

from fastapi import APIRouter, Query

from app.core.config import get_settings
from app.services.ambee_client import AmbeeError
from app.services.cyclone_service import get_cyclone_service
from app.services.geospatial_service import normalize_cone_to_geojson, position_to_geojson, track_to_geojson
from app.utils.errors import ambee_error_to_http

router = APIRouter(prefix="/api/cyclones", tags=["cyclones"])


def _default_coords(lat: float | None, lng: float | None) -> tuple[float, float]:
    settings = get_settings()
    return (
        lat if lat is not None else settings.DEFAULT_LAT,
        lng if lng is not None else settings.DEFAULT_LNG,
    )


@router.get("")
async def get_cyclones(lat: float = Query(...), lng: float = Query(...)):
    """Calls Ambee for the given location and returns the raw response."""
    service = get_cyclone_service()
    try:
        raw = await service.get_raw(lat, lng)
    except AmbeeError as exc:
        raise ambee_error_to_http(exc) from exc
    return {"success": True, "data": raw}


@router.get("/current")
async def get_current(
    lat: float = Query(None),
    lng: float = Query(None),
):
    """Returns the current cyclone information, normalized for the frontend."""
    lat, lng = _default_coords(lat, lng)
    service = get_cyclone_service()
    try:
        cyclone = await service.get_normalized(lat, lng)
    except AmbeeError as exc:
        raise ambee_error_to_http(exc) from exc
    return {"success": True, "data": cyclone.model_dump(exclude={"raw"})}


@router.get("/raw")
async def get_raw(
    lat: float = Query(None),
    lng: float = Query(None),
):
    """Returns the raw Ambee response for debugging."""
    lat, lng = _default_coords(lat, lng)
    service = get_cyclone_service()
    try:
        raw = await service.get_raw(lat, lng)
    except AmbeeError as exc:
        raise ambee_error_to_http(exc) from exc
    return {"success": True, "data": raw}


@router.get("/track")
async def get_track(
    lat: float = Query(None),
    lng: float = Query(None),
):
    lat, lng = _default_coords(lat, lng)
    service = get_cyclone_service()
    try:
        cyclone = await service.get_normalized(lat, lng)
    except AmbeeError as exc:
        raise ambee_error_to_http(exc) from exc

    return {
        "success": True,
        "data": {
            "storm": {"id": cyclone.id, "name": cyclone.name, "category": cyclone.category},
            "current_position": position_to_geojson(cyclone.current_position.lat, cyclone.current_position.lng),
            "historical_track": track_to_geojson(cyclone.track),
            "forecast_track": track_to_geojson(cyclone.forecast),
        },
    }


@router.get("/wind")
async def get_wind(
    lat: float = Query(None),
    lng: float = Query(None),
):
    lat, lng = _default_coords(lat, lng)
    service = get_cyclone_service()
    try:
        cyclone = await service.get_normalized(lat, lng)
    except AmbeeError as exc:
        raise ambee_error_to_http(exc) from exc

    return {
        "success": True,
        "data": {
            "wind_speed": {"kph": cyclone.wind.kph, "kts": cyclone.wind.kts, "mph": cyclone.wind.mph},
            "gust_speed": cyclone.wind.gust_kph,
            "wind_radii": cyclone.wind_radii,
        },
    }


@router.get("/cone")
async def get_cone(
    lat: float = Query(None),
    lng: float = Query(None),
):
    lat, lng = _default_coords(lat, lng)
    service = get_cyclone_service()
    try:
        cyclone = await service.get_normalized(lat, lng)
    except AmbeeError as exc:
        raise ambee_error_to_http(exc) from exc

    return {"success": True, "data": normalize_cone_to_geojson(cyclone.error_cone)}
