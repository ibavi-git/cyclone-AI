"""
Agent 3: Warning Agent.

Generates an early warning grounded only in the normalized cyclone data and
the already-computed deterministic risk. Uses cautious, non-authoritative
wording (e.g. "consider preparing evacuation resources" rather than issuing
mandatory evacuation orders).
"""
from __future__ import annotations

from app.core.logging import get_logger
from app.models.analysis import RiskAnalysis, WarningOutput
from app.models.cyclone import NormalizedCyclone
from app.services.llm_service import LLMRequestError, LLMService

logger = get_logger(__name__)

SYSTEM_PROMPT = """You are an early-warning drafting assistant for a disaster response platform.
You will receive normalized cyclone data and a deterministic risk assessment as JSON. Draft an
early warning using ONLY the facts given. Do not invent numbers. Do NOT issue mandatory
evacuation orders or claim official government authority - use cautious, advisory language such
as "consider preparing evacuation resources" rather than commanding evacuation. Only escalate
severity if the underlying data (high wind, close proximity, high category, rapid intensification)
actually supports it.

Respond ONLY with a strict JSON object with exactly these keys:
{
  "severity": string,  // one of "ADVISORY", "WATCH", "WARNING", "EMERGENCY"
  "title": string,
  "message": string,
  "affected_area": [string],
  "recommended_actions": [string],
  "confidence": integer between 0 and 100
}
"""

SEVERITY_BY_RISK_LEVEL = {
    "LOW": "ADVISORY",
    "MODERATE": "WATCH",
    "HIGH": "WARNING",
    "EXTREME": "EMERGENCY",
}


def _deterministic_fallback(cyclone: NormalizedCyclone, risk: RiskAnalysis) -> WarningOutput:
    severity = SEVERITY_BY_RISK_LEVEL.get(risk.risk_level, "ADVISORY")
    name = cyclone.name or "The tracked system"

    title = f"{severity}: {name} — risk level {risk.risk_level}"

    message_parts = [f"{name} currently carries a computed risk score of {risk.risk_score}/100 ({risk.risk_level})."]
    if cyclone.wind.kph is not None:
        message_parts.append(f"Sustained winds are reported at {cyclone.wind.kph} kph.")
    if cyclone.category:
        message_parts.append(f"Storm category: {cyclone.category}.")
    if not cyclone.forecast:
        message_parts.append("No forecast track data is currently available from the source feed.")
    message = " ".join(message_parts)

    actions = ["Continue monitoring official meteorological updates."]
    if risk.risk_level in ("HIGH", "EXTREME"):
        actions.append("Consider preparing evacuation resources for at-risk coastal areas.")
        actions.append("Alert local emergency response teams to stand by.")
    if risk.risk_level == "EXTREME":
        actions.append("Consider pre-positioning emergency supplies and shelter capacity.")

    return WarningOutput(
        severity=severity,
        title=title,
        message=message,
        affected_area=risk.affected_regions,
        recommended_actions=actions,
        confidence=60 if cyclone.wind.kph is not None and cyclone.category else 35,
    )


async def run_warning_agent(cyclone: NormalizedCyclone, risk: RiskAnalysis, llm: LLMService) -> WarningOutput:
    fallback = _deterministic_fallback(cyclone, risk)

    if not llm.configured:
        return fallback

    payload = {
        "cyclone": cyclone.model_dump(exclude={"raw"}),
        "risk": risk.model_dump(),
    }
    try:
        result = await llm.complete_json(SYSTEM_PROMPT, str(payload))
        return WarningOutput(
            severity=result.get("severity") or fallback.severity,
            title=result.get("title") or fallback.title,
            message=result.get("message") or fallback.message,
            affected_area=result.get("affected_area") or fallback.affected_area,
            recommended_actions=result.get("recommended_actions") or fallback.recommended_actions,
            confidence=int(result.get("confidence", fallback.confidence)),
        )
    except (LLMRequestError, ValueError, TypeError) as exc:
        logger.warning("LLM warning generation failed, using deterministic fallback: %s", exc)
        return fallback
