"""`POST /v1/water-coverage`: the pre-plan current and depth check (SCRUM-1373)."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app

# San Juan marks near recorded stations, inside the San Juan depth box.
COVERED = [
    {"latitude": 48.40619, "longitude": -122.64312},
    {"latitude": 48.59247, "longitude": -122.98957},
]
# San Francisco Bay marks: inside the depth box, with no current station within 20 nm.
IN_BOX_NO_CURRENT = [
    {"latitude": 37.82, "longitude": -122.42},
    {"latitude": 37.83, "longitude": -122.38},
]
# Open ocean: outside every depth box and every current station.
OUTSIDE_BOTH = [
    {"latitude": 40.0, "longitude": -40.0},
    {"latitude": 40.01, "longitude": -40.0},
]
CURRENT_ONLY = (
    "Water current data is not available for this area. No water current station is within 20 nm "
    "of this course. The plan will use wind and wave data only."
)
DEPTH_SENTENCE = "Water depth data is not available for this area, so shallow water is not warned."


@pytest.fixture
def client() -> Iterator[TestClient]:
    application = create_app(Settings(environment="test"), url="sqlite:///:memory:")
    with TestClient(application) as client:
        yield client
    application.state.session_factory.kw["bind"].dispose()


def test_a_course_in_current_and_depth_coverage_needs_no_notice(client: TestClient) -> None:
    response = client.post("/v1/water-coverage", json={"positions": COVERED})
    assert response.status_code == 200, response.text
    assert response.json() == {
        "current_station_in_range": True,
        "in_depth_box": True,
        "notice": None,
    }


def test_inside_a_depth_box_the_notice_leaves_the_depth_sentence_off(client: TestClient) -> None:
    response = client.post("/v1/water-coverage", json={"positions": IN_BOX_NO_CURRENT})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["current_station_in_range"] is False
    assert body["in_depth_box"] is True
    assert body["notice"] == CURRENT_ONLY


def test_outside_every_depth_box_the_notice_adds_the_depth_sentence(client: TestClient) -> None:
    response = client.post("/v1/water-coverage", json={"positions": OUTSIDE_BOTH})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["current_station_in_range"] is False
    assert body["in_depth_box"] is False
    assert body["notice"] == f"{CURRENT_ONLY} {DEPTH_SENTENCE}"


def test_a_course_needs_at_least_two_positions(client: TestClient) -> None:
    response = client.post("/v1/water-coverage", json={"positions": COVERED[:1]})
    assert response.status_code == 422
