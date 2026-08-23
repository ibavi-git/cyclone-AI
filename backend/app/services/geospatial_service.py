"""
Small geospatial helpers: distance calculation and GeoJSON conversion.
No external geo libraries required - uses the haversine formula.
"""
from __future__ import annotations

import math
from typing import Any, Optional

from app.models.cyclone import NormalizedCyclone, TrackPoint

EARTH_RADIUS_KM = 6371.0


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Great-circle distance between two points, in kilometers."""
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lng2 - lng1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(min(1.0, math.sqrt(a)))


def distance_to_target_km(cyclone: NormalizedCyclone, target_lat: float, target_lng: float) -> Optional[float]:
    pos = cyclone.current_position
    if pos.lat is None or pos.lng is None:
        return None
    return haversine_km(pos.lat, pos.lng, target_lat, target_lng)


def closest_forecast_distance_km(
    cyclone: NormalizedCyclone, target_lat: float, target_lng: float
) -> Optional[float]:
    distances = []
    for point in cyclone.forecast:
        if point.lat is not None and point.lng is not None:
            distances.append(haversine_km(point.lat, point.lng, target_lat, target_lng))
    if not distances:
        return None
    return min(distances)


def track_to_geojson(points: list[TrackPoint]) -> dict[str, Any]:
    """Convert a list of track points into a GeoJSON LineString Feature
    (plus each point as a Point feature), skipping any point missing
    coordinates."""
    coordinates = [[p.lng, p.lat] for p in points if p.lat is not None and p.lng is not None]
    line_feature = {
        "type": "Feature",
        "geometry": {"type": "LineString", "coordinates": coordinates} if coordinates else None,
        "properties": {"kind": "track"},
    }
    point_features = [
        {
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [p.lng, p.lat]},
            "properties": {
                "timestamp": p.timestamp,
                "wind_kph": p.wind_kph,
                "pressure_mb": p.pressure_mb,
                "category": p.category,
            },
        }
        for p in points
        if p.lat is not None and p.lng is not None
    ]
    return {"type": "FeatureCollection", "features": [line_feature] + point_features if coordinates else point_features}


def position_to_geojson(lat: Optional[float], lng: Optional[float], properties: Optional[dict] = None) -> Optional[dict[str, Any]]:
    if lat is None or lng is None:
        return None
    return {
        "type": "Feature",
        "geometry": {"type": "Point", "coordinates": [lng, lat]},
        "properties": properties or {},
    }


def normalize_cone_to_geojson(raw_cone: Any) -> Optional[dict[str, Any]]:
    """If Ambee already provided GeoJSON for the error cone, pass it through
    unmodified. If it provided something else recognizable, wrap it; never
    invent geometry that wasn't supplied."""
    if raw_cone is None:
        return None
    if isinstance(raw_cone, dict) and raw_cone.get("type") in {
        "Feature",
        "FeatureCollection",
        "Polygon",
        "MultiPolygon",
    }:
        return raw_cone
    # Unknown shape - preserve as-is under a namespaced key so nothing is lost.
    return {"type": "Unknown", "raw": raw_cone}
