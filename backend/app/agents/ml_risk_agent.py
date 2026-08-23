"""ML risk prediction with an explicit deterministic fallback.

The trained model expects IBTrACS units. Live Ambee data does not always
include every IBTrACS feature, so the model is never fed fabricated zeros.
"""
from __future__ import annotations

import math
import os
from datetime import datetime
from functools import lru_cache
from typing import Any

import joblib
import pandas as pd

from app.models.analysis import RiskAnalysis
from app.models.cyclone import NormalizedCyclone
from app.services.geospatial_service import distance_to_target_km

MODEL_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "ml", "risk_model.joblib"))


@lru_cache(maxsize=1)
def _load_model() -> dict[str, Any] | None:
    if not os.path.isfile(MODEL_PATH):
        return None
    try:
        bundle = joblib.load(MODEL_PATH)
    except (OSError, ValueError, KeyError, ImportError):
        return None
    if not all(key in bundle for key in ("model", "imputer", "features", "classes")):
        return None
    return bundle


def predict_risk(
    wind_kt: float,
    pressure_mb: float,
    lat: float,
    lon: float,
    dist2land_km: float,
    storm_speed_kt: float,
    storm_dir_deg: float,
) -> dict[str, Any]:
    """Predict a category from complete, IBTrACS-compatible feature values."""
    bundle = _load_model()
    if bundle is None:
        return {"category": "LOW", "confidence": None, "source": "fallback_model_unavailable"}

    values = {
        "USA_WIND": wind_kt,
        "USA_PRES": pressure_mb,
        "LAT": lat,
        "LON": lon,
        "DIST2LAND": dist2land_km,
        "STORM_SPEED": storm_speed_kt,
        "STORM_DIR": storm_dir_deg,
    }
    features = bundle["features"]
    row = pd.DataFrame([[values[feature] for feature in features]], columns=features)
    probabilities = bundle["model"].predict_proba(bundle["imputer"].transform(row))[0]
    classes = list(bundle["classes"])
    best_index = int(probabilities.argmax())
    return {
        "category": str(classes[best_index]),
        "confidence": float(probabilities[best_index]),
        "source": "ml",
    }


def _bearing_degrees(start_lat: float, start_lng: float, end_lat: float, end_lng: float) -> float:
    start = math.radians(start_lat)
    end = math.radians(end_lat)
    delta_lng = math.radians(end_lng - start_lng)
    bearing = math.degrees(math.atan2(
        math.sin(delta_lng) * math.cos(end),
        math.cos(start) * math.sin(end) - math.sin(start) * math.cos(end) * math.cos(delta_lng),
    ))
    return (bearing + 360) % 360


def _derived_motion(cyclone: NormalizedCyclone) -> tuple[float | None, float | None]:
    points = [point for point in cyclone.track if point.lat is not None and point.lng is not None]
    if len(points) < 2:
        return None, None
    previous, latest = points[-2], points[-1]
    speed_unit = (cyclone.movement.speed_unit or "").lower()
    if cyclone.movement.speed is not None:
        if speed_unit in {"kt", "kts", "knot", "knots"}:
            speed_kt = cyclone.movement.speed
        elif speed_unit in {"kph", "kmh", "km/h"}:
            speed_kt = cyclone.movement.speed / 1.852
        else:
            speed_kt = None
    else:
        speed_kt = None
        if previous.timestamp and latest.timestamp:
            try:
                previous_time = datetime.fromisoformat(previous.timestamp.replace("Z", "+00:00"))
                latest_time = datetime.fromisoformat(latest.timestamp.replace("Z", "+00:00"))
                elapsed_hours = (latest_time - previous_time).total_seconds() / 3600
                if elapsed_hours > 0:
                    distance_km = _distance_km(previous.lat, previous.lng, latest.lat, latest.lng)
                    speed_kt = distance_km / elapsed_hours / 1.852
            except (TypeError, ValueError):
                speed_kt = None
    direction = _bearing_degrees(previous.lat, previous.lng, latest.lat, latest.lng)
    return speed_kt, direction


def _distance_km(start_lat: float, start_lng: float, end_lat: float, end_lng: float) -> float:
    radius_km = 6371.0
    lat_delta = math.radians(end_lat - start_lat)
    lng_delta = math.radians(end_lng - start_lng)
    start = math.radians(start_lat)
    end = math.radians(end_lat)
    haversine = math.sin(lat_delta / 2) ** 2 + math.cos(start) * math.cos(end) * math.sin(lng_delta / 2) ** 2
    return 2 * radius_km * math.asin(min(1.0, math.sqrt(haversine)))


def compute_deterministic_risk(cyclone: NormalizedCyclone, target_lat: float, target_lng: float) -> RiskAnalysis:
    """Conservative fallback retained for incomplete live Ambee inputs."""
    wind_score = min(50, round((cyclone.wind.kph or 0) / 5))
    category_score = min(25, int(cyclone.category) * 5) if (cyclone.category or "").isdigit() else 0
    distance = distance_to_target_km(cyclone, target_lat, target_lng)
    proximity_score = 25 if distance is not None and distance <= 100 else 15 if distance is not None and distance <= 300 else 0
    score = min(100, wind_score + category_score + proximity_score)
    level = "EXTREME" if score >= 80 else "HIGH" if score >= 60 else "MODERATE" if score >= 30 else "LOW"
    factors = []
    if cyclone.wind.kph is not None:
        factors.append(f"Reported wind speed: {cyclone.wind.kph:g} kph")
    if distance is not None:
        factors.append(f"Current position is {distance:.0f} km from the queried location")
    if not factors:
        factors.append("Insufficient upstream data to compute a detailed risk score")
    return RiskAnalysis(
        risk_score=score,
        risk_level=level,
        factors=factors,
        affected_regions=[],
        reasoning=f"Deterministic fallback score {score}/100 ({level}); ML inputs are incomplete.",
        category=level,
        confidence=None,
        source="fallback_missing_features",
        missing_features=[],
    )


def risk_for_cyclone(cyclone: NormalizedCyclone, target_lat: float, target_lng: float) -> RiskAnalysis:
    """Use ML only with seven real/derived features; otherwise be explicit."""
    motion_speed, motion_direction = _derived_motion(cyclone)
    values = {
        "USA_WIND": cyclone.wind.kts,
        "USA_PRES": cyclone.pressure.mb,
        "LAT": cyclone.current_position.lat,
        "LON": cyclone.current_position.lng,
        "DIST2LAND": cyclone.dist2land_km,
        "STORM_SPEED": motion_speed,
        "STORM_DIR": motion_direction,
    }
    missing = [name for name, value in values.items() if value is None]
    if missing:
        fallback = compute_deterministic_risk(cyclone, target_lat, target_lng)
        fallback.missing_features = missing
        fallback.reasoning = f"Deterministic fallback score {fallback.risk_score}/100 ({fallback.risk_level}); missing ML inputs: {', '.join(missing)}."
        return fallback

    prediction = predict_risk(
        wind_kt=values["USA_WIND"], pressure_mb=values["USA_PRES"],
        lat=values["LAT"], lon=values["LON"], dist2land_km=values["DIST2LAND"],
        storm_speed_kt=values["STORM_SPEED"], storm_dir_deg=values["STORM_DIR"],
    )
    category = prediction["category"]
    score = {"LOW": 15, "MODERATE": 40, "HIGH": 70, "EXTREME": 90}.get(category, 0)
    return RiskAnalysis(
        risk_score=score,
        risk_level=category,
        factors=["Seven trained ML features available"],
        reasoning="Random Forest prediction from the trained IBTrACS risk model.",
        category=category,
        confidence=prediction["confidence"],
        source=prediction["source"],
        missing_features=[],
    )
