"""
Cyclone service: fetches from Ambee (via AmbeeClient), applies a simple
in-memory TTL cache, and normalizes the raw payload into our internal
NormalizedCyclone model.

Normalization is intentionally defensive: the real shape of the Ambee
`disasters/processed/latest/by-lat-lng` payload can vary by event and by
plan, so we look for the field names the Ambee docs describe, and fall back
to None rather than guessing/fabricating a value. The raw payload is always
preserved on `NormalizedCyclone.raw` so nothing is lost even if our mapping
misses a field.
"""
from __future__ import annotations

import time
from typing import Any, Optional

from app.core.config import Settings, get_settings
from app.core.logging import get_logger
from app.models.cyclone import LatLng, Movement, NormalizedCyclone, Pressure, TrackPoint, Wind
from app.services.ambee_client import AmbeeClient

logger = get_logger(__name__)


def _first(d: dict[str, Any], *keys: str) -> Any:
    """Return the first present, non-None value among the given keys."""
    for k in keys:
        if k in d and d[k] is not None:
            return d[k]
    return None


def _as_float(value: Any) -> Optional[float]:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _extract_event(raw: dict[str, Any]) -> dict[str, Any]:
    """Ambee's `data` payload is typically a list of disaster events; find
    the most relevant tropical-cyclone (TC) entry, or fall back to the
    envelope itself."""
    data = raw.get("data") if isinstance(raw, dict) else None
    if isinstance(data, list) and data:
        for entry in data:
            if isinstance(entry, dict) and str(entry.get("eventType", entry.get("event_type", ""))).upper() == "TC":
                return entry
        first = data[0]
        if isinstance(first, dict):
            return first
    if isinstance(data, dict):
        return data
    return raw if isinstance(raw, dict) else {}


def _extract_track_points(raw_points: Any) -> list[TrackPoint]:
    points: list[TrackPoint] = []
    if not isinstance(raw_points, list):
        return points
    for item in raw_points:
        if not isinstance(item, dict):
            continue
        lat = _as_float(_first(item, "lat", "latitude"))
        lng = _as_float(_first(item, "lng", "lon", "longitude"))
        points.append(
            TrackPoint(
                lat=lat,
                lng=lng,
                timestamp=_first(item, "timestamp", "time", "date", "validTime"),
                wind_kph=_as_float(_first(item, "windSpeed", "wind_speed", "windKph", "wind_kph")),
                pressure_mb=_as_float(_first(item, "pressure", "pressureMb", "pressure_mb")),
                category=_first(item, "category", "stormCategory", "storm_category"),
                raw=item,
            )
        )
    return points


def normalize_cyclone(raw: dict[str, Any], query_lat: float, query_lng: float) -> NormalizedCyclone:
    event = _extract_event(raw)

    lat = _as_float(_first(event, "lat", "latitude", "currentLat"))
    lng = _as_float(_first(event, "lng", "lon", "longitude", "currentLng"))

    wind_kph = _as_float(_first(event, "windSpeed", "wind_speed", "windKph", "wind_kph"))
    wind_kts = _as_float(_first(event, "windSpeedKts", "wind_speed_kts", "windKts"))
    wind_mph = _as_float(_first(event, "windSpeedMph", "wind_speed_mph", "windMph"))
    gust_kph = _as_float(_first(event, "gustSpeed", "gust_speed", "gustKph"))

    pressure_mb = _as_float(_first(event, "pressure", "pressureMb", "pressure_mb", "centralPressure"))

    track_raw = _first(event, "track", "historicalTrack", "historical_track", "pastTrack")
    forecast_raw = _first(event, "forecast", "forecastTrack", "forecast_track", "predictedTrack")

    return NormalizedCyclone(
        id=_first(event, "id", "eventId", "stormId", "storm_id"),
        name=_first(event, "name", "stormName", "storm_name", "cycloneName"),
        type=_first(event, "eventType", "event_type", "type"),
        category=_first(event, "category", "stormCategory", "storm_category", "severity"),
        current_position=LatLng(lat=lat, lng=lng),
        movement=Movement(
            direction=_first(event, "movementDirection", "direction", "movement_direction"),
            speed=_as_float(_first(event, "movementSpeed", "speed", "movement_speed")),
            speed_unit=_first(event, "movementSpeedUnit", "speedUnit"),
        ),
        wind=Wind(kph=wind_kph, kts=wind_kts, mph=wind_mph, gust_kph=gust_kph),
        pressure=Pressure(mb=pressure_mb),
        track=_extract_track_points(track_raw),
        forecast=_extract_track_points(forecast_raw),
        error_cone=_first(event, "errorCone", "error_cone", "cone", "uncertaintyCone"),
        wind_radii=_first(event, "windRadii", "wind_radii"),
        dist2land_km=_as_float(_first(event, "DIST2LAND", "dist2land", "dist2land_km", "distanceToLand")),
        query=LatLng(lat=query_lat, lng=query_lng),
        raw=raw,
    )


class _CacheEntry:
    __slots__ = ("raw", "normalized", "fetched_at")

    def __init__(self, raw: dict[str, Any], normalized: NormalizedCyclone, fetched_at: float):
        self.raw = raw
        self.normalized = normalized
        self.fetched_at = fetched_at


class CycloneService:
    """Fetches + normalizes cyclone data, with a simple in-memory TTL cache
    keyed by rounded (lat, lng). Not thread/process shared - fine for a
    single local dev instance without Redis."""

    def __init__(self, ambee_client: Optional[AmbeeClient] = None, settings: Optional[Settings] = None):
        self._settings = settings or get_settings()
        self._client = ambee_client or AmbeeClient(self._settings)
        self._cache: dict[tuple[float, float], _CacheEntry] = {}

    def _cache_key(self, lat: float, lng: float) -> tuple[float, float]:
        return (round(lat, 3), round(lng, 3))

    def _get_cached(self, lat: float, lng: float) -> Optional[_CacheEntry]:
        entry = self._cache.get(self._cache_key(lat, lng))
        if entry is None:
            return None
        age = time.time() - entry.fetched_at
        if age > self._settings.CACHE_TTL_SECONDS:
            return None
        return entry

    def cache_status(self, lat: float, lng: float) -> dict[str, Any]:
        entry = self._cache.get(self._cache_key(lat, lng))
        if entry is None:
            return {"cached": False, "age_seconds": None}
        age = time.time() - entry.fetched_at
        return {"cached": age <= self._settings.CACHE_TTL_SECONDS, "age_seconds": round(age, 1)}

    async def get_raw(self, lat: float, lng: float, force_refresh: bool = False) -> dict[str, Any]:
        if not force_refresh:
            cached = self._get_cached(lat, lng)
            if cached is not None:
                return cached.raw
        raw = await self._client.get_cyclones(lat, lng)
        normalized = normalize_cyclone(raw, lat, lng)
        self._cache[self._cache_key(lat, lng)] = _CacheEntry(raw, normalized, time.time())
        return raw

    async def get_normalized(self, lat: float, lng: float, force_refresh: bool = False) -> NormalizedCyclone:
        if not force_refresh:
            cached = self._get_cached(lat, lng)
            if cached is not None:
                return cached.normalized
        raw = await self._client.get_cyclones(lat, lng)
        normalized = normalize_cyclone(raw, lat, lng)
        self._cache[self._cache_key(lat, lng)] = _CacheEntry(raw, normalized, time.time())
        return normalized


_service_singleton: Optional[CycloneService] = None


def get_cyclone_service() -> CycloneService:
    global _service_singleton
    if _service_singleton is None:
        _service_singleton = CycloneService()
    return _service_singleton
