import pytest
from fastapi.testclient import TestClient

import app.services.cyclone_service as cyclone_service_module
from app.main import app
from app.services.cyclone_service import CycloneService, normalize_cyclone
from tests.conftest import SAMPLE_AMBEE_RESPONSE


class _StubCycloneService(CycloneService):
    def __init__(self):
        from app.core.config import get_settings

        self._settings = get_settings()
        self._cache = {}
        self._client = None

    async def get_normalized(self, lat, lng, force_refresh=False):
        return normalize_cyclone(SAMPLE_AMBEE_RESPONSE, lat, lng)

    async def get_raw(self, lat, lng, force_refresh=False):
        return SAMPLE_AMBEE_RESPONSE

    def cache_status(self, lat, lng):
        return {"cached": True, "age_seconds": 5}


@pytest.fixture(autouse=True)
def _patch_cyclone_service(monkeypatch):
    stub = _StubCycloneService()
    monkeypatch.setattr(cyclone_service_module, "_service_singleton", stub)

    import app.agents.orchestrator as orch_module

    orch_module._orchestrator_singleton = None
    from app.agents.orchestrator import CycloneIntelligenceOrchestrator
    from app.services.llm_service import LLMService

    orch_module._orchestrator_singleton = CycloneIntelligenceOrchestrator(
        cyclone_service=stub, llm_service=LLMService()
    )
    yield


def test_health():
    client = TestClient(app)
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok", "service": "cyclone-intelligence-backend"}


def test_dashboard_endpoint():
    client = TestClient(app)
    resp = client.get("/api/dashboard?lat=15.5&lng=82.3")
    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is True
    data = body["data"]
    for key in ["timestamp", "cyclone", "track", "forecast", "wind", "error_cone", "risk", "ai_analysis", "warning", "response_plan"]:
        assert key in data


def test_cyclones_current_endpoint():
    client = TestClient(app)
    resp = client.get("/api/cyclones/current?lat=15.5&lng=82.3")
    assert resp.status_code == 200
    assert resp.json()["data"]["name"] == "Cyclone Test"
