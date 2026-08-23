"""
Supervisor Agent.

Orchestrates: CycloneAgent (normalization) -> Risk Agent -> Impact Agent ->
Alert Agent, and calls Gemini (via LLMService) only for the natural-language
situation summary. Produces the single normalized object the dashboard/API
contract expects:

{
  "cyclone": {...},
  "risk": {"score": int, "level": str, "factors": [...]},
  "impact": {"locations": [...]},
  "alerts": [...],
  "ai": {"summary": "..."},
  "updated_at": "..."
}

Gemini/LLM is entirely optional - if LLM_API_KEY is missing, every step
still runs, and the "ai.summary" field falls back to a deterministic,
rule-based narrative from the same underlying data.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from app.agents.alert_agent import run_alert_agent
from app.agents.cyclone_analysis_agent import run_cyclone_analysis
from app.agents.forecast_agent import run_forecast_agent
from app.agents.impact_agent import run_impact_agent
from app.agents.risk_agent import run_risk_agent
from app.core.config import Settings, get_settings
from app.models.cyclone import NormalizedCyclone
from app.services.cyclone_service import CycloneService, get_cyclone_service
from app.services.llm_service import LLMService, get_llm_service


class SupervisorAgent:
    def __init__(
        self,
        cyclone_service: CycloneService | None = None,
        llm_service: LLMService | None = None,
        settings: Settings | None = None,
    ):
        self._cyclone_service = cyclone_service or get_cyclone_service()
        self._llm = llm_service or get_llm_service()
        self._settings = settings or get_settings()

    async def get_cyclone(self, lat: float, lng: float) -> NormalizedCyclone:
        """CycloneAgent: fetch + normalize."""
        return await self._cyclone_service.get_normalized(lat, lng)

    async def run_dashboard(self, lat: float, lng: float) -> dict[str, Any]:
        cyclone = await self.get_cyclone(lat, lng)
        return await self.run_dashboard_from_cyclone(cyclone)

    async def run_dashboard_from_cyclone(self, cyclone: NormalizedCyclone) -> dict[str, Any]:
        # RiskAgent
        risk = await run_risk_agent(cyclone, self._llm, self._settings)

        # ImpactAgent (deterministic, depends on cyclone + risk)
        impact = run_impact_agent(cyclone, risk, self._settings)

        # AlertAgent (depends on cyclone + risk; internally reuses warning_agent)
        alerts = await run_alert_agent(cyclone, risk, self._llm)

        # ForecastAgent (ML model when available, labeled trend fallback otherwise)
        forecast = await run_forecast_agent(cyclone, risk, self._llm)

        # AI narrative summary - Gemini only if configured, deterministic otherwise.
        analysis = await run_cyclone_analysis(cyclone, self._llm)

        cyclone_active = any(
            v is not None
            for v in [
                cyclone.id,
                cyclone.name,
                cyclone.wind.kph,
                cyclone.current_position.lat,
            ]
        )

        return {
            "cyclone_active": cyclone_active,
            "cyclone": cyclone.model_dump(exclude={"raw"}),
            "risk": {
                "score": risk.risk_score,
                "level": risk.risk_level,
                "factors": risk.factors,
                "reasoning": risk.reasoning,
            },
            "impact": {
                "level": impact.impact_level,
                "locations": [loc.model_dump() for loc in impact.locations],
                "reasoning": impact.reasoning,
            },
            "alerts": [a.model_dump() for a in alerts],
            "ml_forecast": forecast.model_dump(),
            "ai": {
                "summary": analysis.summary,
                "intensity": analysis.intensity,
                "trend": analysis.trend,
                "movement": analysis.movement,
                "forecast_summary": analysis.forecast_summary,
                "confidence": analysis.confidence,
                "llm_used": self._llm.configured,
            },
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }


_supervisor_singleton: SupervisorAgent | None = None


def get_supervisor() -> SupervisorAgent:
    global _supervisor_singleton
    if _supervisor_singleton is None:
        _supervisor_singleton = SupervisorAgent()
    return _supervisor_singleton
