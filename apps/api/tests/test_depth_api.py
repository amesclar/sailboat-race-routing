"""`GET /v1/depth`: which water the depth check covers (SCRUM-880).

The page asks once, before any plan, and shows the answer beside the course: the boxes are the
service's, so the route is the only place that can say them.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.depth_mask import clear_cache
from app.main import create_app


@pytest.fixture
def client() -> Iterator[TestClient]:
    """An application on an in-memory database, reading the bundled grid."""
    application = create_app(Settings(environment="test"), url="sqlite:///:memory:")
    with TestClient(application) as client:
        yield client
    application.state.session_factory.kw["bind"].dispose()


def test_the_route_names_every_recorded_box_and_its_source(client: TestClient) -> None:
    """A crew reading the notice sees which waters are recorded, and the day it was taken."""
    response = client.get("/v1/depth")

    assert response.status_code == 200
    body = response.json()
    assert body["available"] is True
    assert "NOAA ENC" in body["source"]
    assert body["retrieved_at"] == "2026-12-28"
    assert body["cell_deg"] == pytest.approx(180.0 / 21_600)

    boxes = body["boxes"]
    assert [box["name"] for box in boxes] == [
        "San Francisco Bay",
        "San Juan Islands",
        "Admiralty Inlet and Puget Sound",
        "Bellingham Bay to Point Roberts",
    ]
    for box in boxes:
        assert box["east"] > box["west"]
        assert box["north"] > box["south"]
    assert boxes[0]["west"] == pytest.approx(-122.55)
    assert boxes[1]["south"] == pytest.approx(48.35)
    # Each box names its own day, so a box recorded later is not dated by the older ones.
    assert [box["retrieved_at"] for box in boxes] == [
        "2026-12-08",
        "2026-12-08",
        "2026-12-09",
        "2026-12-28",
    ]
    assert boxes[2]["west"] == pytest.approx(-122.85)
    assert boxes[2]["north"] == pytest.approx(48.45)
    assert boxes[3]["west"] == pytest.approx(-123.05)
    assert boxes[3]["south"] == pytest.approx(48.525)
    assert boxes[3]["north"] == pytest.approx(49.008333, abs=1e-6)


def test_a_missing_grid_is_an_answer_rather_than_an_error(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """No asset means "nothing recorded", which the page shows as depth not checked."""
    monkeypatch.setenv("DEPTH_MASK_PATH", str(tmp_path) + "/gone.bin.z")
    clear_cache()

    response = client.get("/v1/depth")

    assert response.status_code == 200
    body = response.json()
    assert body == {
        "available": False,
        "source": None,
        "retrieved_at": None,
        "cell_deg": None,
        "boxes": [],
    }
    clear_cache()
