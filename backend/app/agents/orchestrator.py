"""
CycloneIntelligenceOrchestrator: runs the full pipeline

Ambee -> Normalization -> Cyclone Analysis Agent -> Risk Agent
      -> Warning Agent -> Emergency Response Agent -> Unified Result
"""
from __future__ import annotations

from app.agents.cyclone_analysis_agent import run_cyclone_analysis
from app.agents.response_agent import run_response_agent
from app.agents.ml_risk_agent import risk_for_cyclone
from app.agents.warning_agent import run_warning_agent
from app.core.config import Settings, get_settings
from app.models.analysis import CycloneIntelligenceResult
from app.models.cyclone import NormalizedCyclone
from app.services.cyclone_service import CycloneService, get_cyclone_service
from app.services.llm_service import LLMService, get_llm_service


class CycloneIntelligenceOrchestrator:
    def __init__(
        self,
        cyclone_service: CycloneService | None = None,
        llm_service: LLMService | None = None,
        settings: Settings | None = None,
    ):
        self._cyclone_service = cyclone_service or get_cyclone_service()
        self._llm = llm_service or get_llm_service()
        self._settings = settings or get_settings()

    async def run(self, lat: float, lng: float, force_refresh: bool = False) -> CycloneIntelligenceResult:
        cyclone = await self._cyclone_service.get_normalized(lat, lng, force_refresh=force_refresh)
        return await self.run_from_cyclone(cyclone)

    async def run_from_cyclone(self, cyclone: NormalizedCyclone) -> CycloneIntelligenceResult:
        analysis = await run_cyclone_analysis(cyclone, self._llm)
        risk = risk_for_cyclone(cyclone, cyclone.query.lat, cyclone.query.lng)
        warning = await run_warning_agent(cyclone, risk, self._llm)
        response_plan = await run_response_agent(analysis, risk, warning, self._llm)

        return CycloneIntelligenceResult(
            cyclone=cyclone.model_dump(exclude={"raw"}),
            analysis=analysis,
            risk=risk,
            warning=warning,
            response_plan=response_plan,
        )


_orchestrator_singleton: CycloneIntelligenceOrchestrator | None = None


def get_orchestrator() -> CycloneIntelligenceOrchestrator:
    global _orchestrator_singleton
    if _orchestrator_singleton is None:
        _orchestrator_singleton = CycloneIntelligenceOrchestrator()
    return _orchestrator_singleton
