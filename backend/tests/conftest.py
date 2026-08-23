import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest

from app.core.config import Settings


@pytest.fixture
def settings_with_ambee():
    return Settings(AMBEE_API_KEY="test-key", LLM_API_KEY="")


@pytest.fixture
def settings_no_ambee():
    return Settings(AMBEE_API_KEY="", LLM_API_KEY="")


SAMPLE_AMBEE_RESPONSE = {
    "data": [
        {
            "eventType": "TC",
            "id": "tc-001",
            "name": "Cyclone Test",
            "category": "3",
            "lat": 15.5,
            "lng": 82.3,
            "windSpeed": 185,
            "windSpeedKts": 100,
            "pressure": 950,
            "movementDirection": "NW",
            "movementSpeed": 15,
            "movementSpeedUnit": "kph",
            "track": [
                {"lat": 14.0, "lng": 84.0, "timestamp": "2026-08-20T00:00:00Z", "windSpeed": 120},
                {"lat": 14.8, "lng": 83.0, "timestamp": "2026-08-21T00:00:00Z", "windSpeed": 185},
            ],
            "forecast": [
                {"lat": 16.2, "lng": 81.5, "timestamp": "2026-08-23T00:00:00Z", "windSpeed": 190},
            ],
            "errorCone": {"type": "Polygon", "coordinates": [[[80, 14], [84, 14], [84, 18], [80, 18], [80, 14]]]},
        }
    ]
}
