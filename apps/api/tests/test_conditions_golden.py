"""The `/v1/conditions` body the recorded weekend produced, byte for byte (SCRUM-693).

The refactor behind this ticket must not move a number, a warning or a provenance field. The
golden is the response the pre-package code served, generated from the recorded weekend with a
frozen clock so `retrieved_at` and `age_hours` are deterministic.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.weather import ConditionsService, RecordedSource

FIXTURES = Path(__file__).resolve().parents[3] / "fixtures" / "weather"
GOLDEN = Path(__file__).resolve().parent / "fixtures" / "conditions-golden.json"
FIXED = datetime(2026, 12, 5, 21, 30, tzinfo=UTC)


def test_the_recorded_conditions_body_does_not_move() -> None:
    service = ConditionsService(RecordedSource(FIXTURES), clock=lambda: FIXED)
    app = create_app(
        Settings(environment="test", conditions_recordings=str(FIXTURES)), conditions=service
    )
    response = TestClient(app).get(
        "/v1/conditions",
        params={
            "latitude": 48.53,
            "longitude": -122.95,
            "start": "2026-11-07T10:00:00Z",
            "end": "2026-11-08T18:00:00Z",
        },
    )

    assert response.status_code == 200
    assert response.json() == json.loads(GOLDEN.read_text())
