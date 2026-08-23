"""
Normalized internal cyclone representation.

IMPORTANT: fields that are not present in the upstream Ambee response are
set to None. Nothing here is fabricated.
"""
from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, Field


class LatLng(BaseModel):
    lat: Optional[float] = None
    lng: Optional[float] = None


class Movement(BaseModel):
    direction: Optional[str] = None
    speed: Optional[float] = None
    speed_unit: Optional[str] = None


class Wind(BaseModel):
    kph: Optional[float] = None
    kts: Optional[float] = None
    mph: Optional[float] = None
    gust_kph: Optional[float] = None


class Pressure(BaseModel):
    mb: Optional[float] = None


class TrackPoint(BaseModel):
    """A single point on the historical or forecast track."""
    lat: Optional[float] = None
    lng: Optional[float] = None
    timestamp: Optional[str] = None
    wind_kph: Optional[float] = None
    pressure_mb: Optional[float] = None
    category: Optional[str] = None
    raw: Optional[dict[str, Any]] = None


class NormalizedCyclone(BaseModel):
    id: Optional[str] = None
    name: Optional[str] = None
    type: Optional[str] = None
    category: Optional[str] = None

    current_position: LatLng = Field(default_factory=LatLng)
    movement: Movement = Field(default_factory=Movement)
    wind: Wind = Field(default_factory=Wind)
    pressure: Pressure = Field(default_factory=Pressure)

    track: list[TrackPoint] = Field(default_factory=list)
    forecast: list[TrackPoint] = Field(default_factory=list)
    error_cone: Optional[dict[str, Any]] = None

    wind_radii: Optional[Any] = None
    dist2land_km: Optional[float] = None

    source: str = "ambee"
    query: LatLng = Field(default_factory=LatLng)

    # Preserve the raw upstream payload for debugging / non-lossy access.
    raw: Optional[dict[str, Any]] = None


class CycloneQuery(BaseModel):
    lat: float
    lng: float
