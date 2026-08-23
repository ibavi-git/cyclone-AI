"""
Agent 2: Risk Agent.

Risk scoring is deterministic (computed in Python from real data). The LLM,
when configured, is used only to write the `reasoning` narrative explaining
the already-computed score - it does not invent the score itself.
"""
from __future__ import annotations

from app.core.logging import get_logger
from app.core.config import Settings, get_settings
from app.models.analysis import RiskAnalysis
from app.models.cyclone import NormalizedCyclone
from app.services.geospatial_service import closest_forecast_distance_km, distance_to_target_km
from app.services.llm_service import LLMRequestError, LLMService

logger = get_logger(__name__)

SYSTEM_PROMPT = """You are a disaster-risk explanation assistant. You will receive a
JSON object containing a deterministically computed risk_score (0-100), risk_level, and the
individual factors that produced it. Your ONLY job is to write a clear, concise "reasoning"
narrative (2-4 sentences) explaining why the score is what it is, using ONLY the factors given.
Do NOT change the score or invent any new numeric weather data.

Respond ONLY with a strict JSON object: {"reasoning": string}
"""

CATEGORY_WEIGHTS = {
    "5": 100,
    "4": 85,
    "3": 70,
    "2": 55,
    "1": 40,
    "tropical storm": 25,
    "tropical depression": 10,
}


def _category_score(category: str | None) -> int:
    if not category:
        return 0
    key = str(category).strip().lower()
    for k, v in CATEGORY_WEIGHTS.items():
        if k in key:
            return v
    return 0


def _wind_score(wind_kph: float | None) -> int:
    if wind_kph is None:
        return 0
    # Rough Saffir-Simpson-ish scaling on sustained wind speed in kph.
    if wind_kph >= 250:
        return 100
    if wind_kph >= 210:
        return 90
    if wind_kph >= 178:
        return 75
    if wind_kph >= 154:
        return 60
    if wind_kph >= 119:
        return 45
    if wind_kph >= 63:
        return 25
    return 10


def _proximity_score(distance_km: float | None) -> int:
    if distance_km is None:
        return 0
    if distance_km <= 50:
        return 100
    if distance_km <= 150:
        return 80
    if distance_km <= 300:
        return 55
    if distance_km <= 600:
        return 30
    if distance_km <= 1000:
        return 15
    return 5


def _risk_level(score: int) -> str:
    if score >= 80:
        return "EXTREME"
    if score >= 55:
        return "HIGH"
    if score >= 30:
        return "MODERATE"
    return "LOW"


def compute_deterministic_risk(cyclone: NormalizedCyclone, target_lat: float, target_lng: float) -> RiskAnalysis:
    factors: list[str] = []

    wind_s = _wind_score(cyclone.wind.kph)
    if cyclone.wind.kph is not None:
        factors.append(f"sustained wind {cyclone.wind.kph} kph")

    cat_s = _category_score(cyclone.category)
    if cyclone.category:
        factors.append(f"storm category '{cyclone.category}'")

    current_dist = distance_to_target_km(cyclone, target_lat, target_lng)
    forecast_dist = closest_forecast_distance_km(cyclone, target_lat, target_lng)
    nearest_dist = min([d for d in [current_dist, forecast_dist] if d is not None], default=None)
    prox_s = _proximity_score(nearest_dist)
    if current_dist is not None:
        factors.append(f"current position ~{round(current_dist)} km from target location")
    if forecast_dist is not None:
        factors.append(f"closest forecast track point ~{round(forecast_dist)} km from target location")

    weights = {"wind": 0.35, "category": 0.25, "proximity": 0.40}
    available_weight = 0.0
    weighted_sum = 0.0
    if cyclone.wind.kph is not None:
        weighted_sum += wind_s * weights["wind"]
        available_weight += weights["wind"]
    if cyclone.category:
        weighted_sum += cat_s * weights["category"]
        available_weight += weights["category"]
    if nearest_dist is not None:
        weighted_sum += prox_s * weights["proximity"]
        available_weight += weights["proximity"]

    score = int(round(weighted_sum / available_weight)) if available_weight > 0 else 0
    level = _risk_level(score) if available_weight > 0 else "LOW"

    if not factors:
        factors.append("insufficient upstream data to compute a detailed risk score")

    affected_regions: list[str] = []
    if cyclone.raw:
        # Only surface region info if Ambee actually provided it somewhere obvious.
        for key in ("affectedRegions", "affected_regions", "regions"):
            val = cyclone.raw.get(key) if isinstance(cyclone.raw, dict) else None
            if isinstance(val, list):
                affected_regions = [str(v) for v in val]
                break

    return RiskAnalysis(
        risk_score=score,
        risk_level=level,
        factors=factors,
        affected_regions=affected_regions,
        reasoning=(
            f"Deterministic score {score}/100 ({level}) derived from wind score {wind_s}, "
            f"category score {cat_s}, proximity score {prox_s} (weighted by available data)."
        ),
    )


async def run_risk_agent(
    cyclone: NormalizedCyclone,
    llm: LLMService,
    settings: Settings | None = None,
) -> RiskAnalysis:
    settings = settings or get_settings()
    target_lat = cyclone.query.lat if cyclone.query.lat is not None else settings.DEFAULT_LAT
    target_lng = cyclone.query.lng if cyclone.query.lng is not None else settings.DEFAULT_LNG

    risk = compute_deterministic_risk(cyclone, target_lat, target_lng)

    if not llm.configured:
        return risk

    try:
        payload = risk.model_dump()
        result = await llm.complete_json(SYSTEM_PROMPT, str(payload))
        reasoning = result.get("reasoning")
        if reasoning:
            risk.reasoning = reasoning
    except (LLMRequestError, ValueError, TypeError) as exc:
        logger.warning("LLM risk reasoning failed, keeping deterministic reasoning: %s", exc)

    return risk
