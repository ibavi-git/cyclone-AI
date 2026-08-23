"""
Agent 1: Cyclone Analysis Agent.

Input: NormalizedCyclone
Output: CycloneAnalysis

The LLM (when configured) is used only to phrase a narrative summary based
on the actual numeric data we hand it - it is explicitly instructed never to
invent numerical weather values. If no LLM is configured, a deterministic
rule-based summary is produced instead so the endpoint still works.
"""
from __future__ import annotations

from app.core.logging import get_logger
from app.models.analysis import CycloneAnalysis
from app.models.cyclone import NormalizedCyclone
from app.services.llm_service import LLMRequestError, LLMService

logger = get_logger(__name__)

SYSTEM_PROMPT = """You are a meteorological analysis assistant for a disaster response platform.
You will be given normalized cyclone data as JSON. Analyze intensity, movement, trend, and
forecast trajectory USING ONLY the numbers and fields provided. Never invent, estimate, or
guess any numerical weather value (wind speed, pressure, coordinates, etc.) that is not present
in the input. If a field is null/missing, say the data is unavailable for that aspect instead of
guessing.

Respond ONLY with a strict JSON object with exactly these keys:
{
  "summary": string,
  "intensity": string,
  "trend": string,
  "movement": string,
  "forecast_summary": string,
  "confidence": integer between 0 and 100
}
"confidence" should reflect how complete the underlying data is (low if many fields are null).
"""


def _deterministic_trend(cyclone: NormalizedCyclone) -> str:
    track = cyclone.track
    if len(track) < 2:
        return "insufficient historical data to determine trend"
    winds = [p.wind_kph for p in track if p.wind_kph is not None]
    if len(winds) < 2:
        return "insufficient wind history to determine trend"
    if winds[-1] > winds[0]:
        return "strengthening"
    if winds[-1] < winds[0]:
        return "weakening"
    return "steady"


def _deterministic_fallback(cyclone: NormalizedCyclone) -> CycloneAnalysis:
    """Rule-based fallback used when no LLM is configured, or the LLM call fails.
    Built strictly from fields actually present on the normalized cyclone."""
    parts = []
    if cyclone.name:
        parts.append(f"Cyclone {cyclone.name}")
    else:
        parts.append("This system")

    if cyclone.category:
        parts.append(f"is classified as {cyclone.category}")
    if cyclone.wind.kph is not None:
        parts.append(f"with sustained winds of {cyclone.wind.kph} kph")
    if cyclone.pressure.mb is not None:
        parts.append(f"and central pressure of {cyclone.pressure.mb} mb")

    movement_desc = "movement data unavailable"
    if cyclone.movement.direction or cyclone.movement.speed is not None:
        dir_part = cyclone.movement.direction or "an undetermined direction"
        speed_part = f" at {cyclone.movement.speed} {cyclone.movement.speed_unit or ''}".strip() if cyclone.movement.speed is not None else ""
        movement_desc = f"Moving {dir_part}{speed_part}"

    forecast_desc = (
        f"{len(cyclone.forecast)} forecast track point(s) available"
        if cyclone.forecast
        else "no forecast track data available"
    )

    filled = sum(
        1
        for v in [
            cyclone.name,
            cyclone.category,
            cyclone.wind.kph,
            cyclone.pressure.mb,
            cyclone.movement.direction,
            cyclone.forecast,
        ]
        if v
    )
    confidence = min(100, int((filled / 6) * 100))

    summary = ". ".join(parts) + f". {movement_desc}. {forecast_desc}."

    return CycloneAnalysis(
        summary=summary,
        intensity=cyclone.category or "unknown (not provided by source data)",
        trend=_deterministic_trend(cyclone),
        movement=movement_desc,
        forecast_summary=forecast_desc,
        confidence=confidence,
    )


async def run_cyclone_analysis(cyclone: NormalizedCyclone, llm: LLMService) -> CycloneAnalysis:
    fallback = _deterministic_fallback(cyclone)

    if not llm.configured:
        return fallback

    user_prompt = cyclone.model_dump_json(exclude={"raw"})
    try:
        result = await llm.complete_json(SYSTEM_PROMPT, user_prompt)
        return CycloneAnalysis(
            summary=result.get("summary") or fallback.summary,
            intensity=result.get("intensity") or fallback.intensity,
            trend=result.get("trend") or fallback.trend,
            movement=result.get("movement") or fallback.movement,
            forecast_summary=result.get("forecast_summary") or fallback.forecast_summary,
            confidence=int(result.get("confidence", fallback.confidence)),
        )
    except (LLMRequestError, ValueError, TypeError) as exc:
        logger.warning("LLM cyclone analysis failed, using deterministic fallback: %s", exc)
        return fallback
