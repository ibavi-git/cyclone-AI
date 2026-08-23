"""
Agent 4: Emergency Response Agent.

Generates an operational response plan (recommendations, not official
government orders) from the combined analysis, risk, and warning outputs.
"""
from __future__ import annotations

from app.core.logging import get_logger
from app.models.analysis import CycloneAnalysis, ResponseAction, ResponsePlan, RiskAnalysis, WarningOutput
from app.services.llm_service import LLMRequestError, LLMService

logger = get_logger(__name__)

SYSTEM_PROMPT = """You are an emergency-response planning assistant for a disaster response
platform. You will receive JSON containing a cyclone analysis, a risk assessment, and an early
warning. Produce an operational response plan built ONLY from those inputs. These are
recommendations for responders, not official government evacuation orders.

Respond ONLY with a strict JSON object with exactly these keys:
{
  "priority": string,  // one of "LOW", "MEDIUM", "HIGH", "CRITICAL"
  "actions": [{"priority": integer, "action": string, "reason": string}],
  "resources": [string],
  "monitoring_points": [string]
}
"""

PRIORITY_BY_RISK_LEVEL = {
    "LOW": "LOW",
    "MODERATE": "MEDIUM",
    "HIGH": "HIGH",
    "EXTREME": "CRITICAL",
}


def _deterministic_fallback(analysis: CycloneAnalysis, risk: RiskAnalysis, warning: WarningOutput) -> ResponsePlan:
    priority = PRIORITY_BY_RISK_LEVEL.get(risk.risk_level, "LOW")

    actions: list[ResponseAction] = [
        ResponseAction(priority=1, action="Continue monitoring cyclone track and intensity updates", reason="Baseline situational awareness"),
    ]
    if risk.risk_level in ("MODERATE", "HIGH", "EXTREME"):
        actions.append(
            ResponseAction(
                priority=2,
                action="Monitor coastal areas within the storm's projected path",
                reason=f"Computed risk level is {risk.risk_level} ({risk.risk_score}/100)",
            )
        )
    if risk.risk_level in ("HIGH", "EXTREME"):
        actions.append(
            ResponseAction(priority=3, action="Prepare emergency response teams for possible deployment", reason="Elevated risk score")
        )
        actions.append(
            ResponseAction(priority=4, action="Inspect designated shelters for readiness", reason="Elevated risk score")
        )
    if risk.risk_level == "EXTREME":
        actions.append(
            ResponseAction(priority=5, action="Prepare hospital backup power and supplies", reason="Extreme risk level")
        )
        actions.append(
            ResponseAction(priority=6, action="Monitor ports and coordinate possible closures", reason="Extreme risk level")
        )
        actions.append(
            ResponseAction(priority=7, action="Monitor road networks for evacuation route readiness", reason="Extreme risk level")
        )

    resources = ["Meteorological monitoring feed", "Emergency response personnel"]
    if risk.risk_level in ("HIGH", "EXTREME"):
        resources += ["Shelter facilities", "Medical/hospital backup power"]
    if risk.risk_level == "EXTREME":
        resources += ["Port authority coordination", "Road/transport authority coordination"]

    monitoring_points = ["Storm track and forecast updates", "Wind speed and pressure trend"]
    if risk.affected_regions:
        monitoring_points.append("Conditions in: " + ", ".join(risk.affected_regions))

    return ResponsePlan(
        priority=priority,
        actions=actions,
        resources=resources,
        monitoring_points=monitoring_points,
    )


async def run_response_agent(
    analysis: CycloneAnalysis,
    risk: RiskAnalysis,
    warning: WarningOutput,
    llm: LLMService,
) -> ResponsePlan:
    fallback = _deterministic_fallback(analysis, risk, warning)

    if not llm.configured:
        return fallback

    payload = {
        "analysis": analysis.model_dump(),
        "risk": risk.model_dump(),
        "warning": warning.model_dump(),
    }
    try:
        result = await llm.complete_json(SYSTEM_PROMPT, str(payload))
        actions_raw = result.get("actions") or []
        actions = [
            ResponseAction(
                priority=int(a.get("priority", i + 1)),
                action=a.get("action", ""),
                reason=a.get("reason", ""),
            )
            for i, a in enumerate(actions_raw)
            if a.get("action")
        ] or fallback.actions

        return ResponsePlan(
            priority=result.get("priority") or fallback.priority,
            actions=actions,
            resources=result.get("resources") or fallback.resources,
            monitoring_points=result.get("monitoring_points") or fallback.monitoring_points,
        )
    except (LLMRequestError, ValueError, TypeError) as exc:
        logger.warning("LLM response plan generation failed, using deterministic fallback: %s", exc)
        return fallback
