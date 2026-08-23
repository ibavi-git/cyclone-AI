import pytest

from app.agents.orchestrator import CycloneIntelligenceOrchestrator
from app.core.config import Settings
from app.services.cyclone_service import CycloneService, normalize_cyclone
from app.services.llm_service import LLMService
from tests.conftest import SAMPLE_AMBEE_RESPONSE


class _StubCycloneService(CycloneService):
    def __init__(self, settings):
        self._settings = settings
        self._cache = {}
        self._client = None

    async def get_normalized(self, lat, lng, force_refresh=False):
        return normalize_cyclone(SAMPLE_AMBEE_RESPONSE, lat, lng)


@pytest.mark.asyncio
async def test_orchestrator_runs_full_pipeline_without_llm():
    settings = Settings(AMBEE_API_KEY="test-key", LLM_API_KEY="")
    orchestrator = CycloneIntelligenceOrchestrator(
        cyclone_service=_StubCycloneService(settings),
        llm_service=LLMService(settings=settings),
        settings=settings,
    )

    result = await orchestrator.run(15.5, 82.3)

    assert result.cyclone["name"] == "Cyclone Test"
    assert result.analysis.summary
    assert 0 <= result.risk.risk_score <= 100
    assert result.warning.severity in {"ADVISORY", "WATCH", "WARNING", "EMERGENCY"}
    assert result.response_plan.priority in {"LOW", "MEDIUM", "HIGH", "CRITICAL"}
    assert len(result.response_plan.actions) >= 1
