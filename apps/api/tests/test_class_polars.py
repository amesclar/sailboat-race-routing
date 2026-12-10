from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.class_polars import CLASS_TABLES, OLSON_25, SAN_JUAN_24, class_table_of, points_of
from app.config import Settings
from app.main import create_app


@pytest.fixture
def client() -> Iterator[TestClient]:
    application = create_app(Settings(environment="test"), url="sqlite:///:memory:")
    with TestClient(application) as client:
        yield client
    application.state.session_factory.kw["bind"].dispose()


def _boat(client: TestClient, boat_type: str) -> int:
    response = client.post("/v1/boats", json={"name": "Baseline", "type": boat_type})
    assert response.status_code == 201, response.text
    return int(response.json()["id"])


def test_a_hull_with_a_table_seeds_that_table(client: TestClient) -> None:
    boat_id = _boat(client, "Olson 25")

    response = client.post(f"/v1/boats/{boat_id}/polar-sets/seed")

    assert response.status_code == 201, response.text
    polar = response.json()
    assert polar["name"] == "Olson 25 class baseline"
    assert polar["confidence"] == "estimated"
    # The provenance says what the numbers are, in the row itself: an estimate, not a certificate.
    assert "Not a measurement" in polar["source"]
    assert "Olson 25" in polar["source"]
    assert len(polar["points"]) == len(OLSON_25.twa) * len(OLSON_25.tws)
    cell = next(
        point for point in polar["points"] if point["twa_deg"] == 90 and point["tws_knots"] == 12
    )
    assert cell["speed_knots"] == 6.92


def test_the_hull_matches_however_it_was_typed(client: TestClient) -> None:
    boat_id = _boat(client, "  olson   25 ")

    response = client.post(f"/v1/boats/{boat_id}/polar-sets/seed")

    assert response.status_code == 201, response.text
    assert response.json()["name"] == "Olson 25 class baseline"


def test_the_class_boat_keeps_the_generic_seed(client: TestClient) -> None:
    boat_id = _boat(client, "J/120")

    response = client.post(f"/v1/boats/{boat_id}/polar-sets/seed")

    assert response.status_code == 201, response.text
    assert response.json()["name"] == "J/120 generic"
    assert response.json()["confidence"] == "generic"


def test_the_san_juan_24_seeds_its_own_table(client: TestClient) -> None:
    boat_id = _boat(client, "San Juan 24")

    response = client.post(f"/v1/boats/{boat_id}/polar-sets/seed")

    assert response.status_code == 201, response.text
    polar = response.json()
    assert polar["name"] == "San Juan 24 class baseline"
    assert polar["confidence"] == "estimated"
    assert "Not a measurement" in polar["source"]
    cell = next(
        point for point in polar["points"] if point["twa_deg"] == 180 and point["tws_knots"] == 6
    )
    assert cell["speed_knots"] == 2.50


def test_another_hull_is_refused_rather_than_given_these_numbers(client: TestClient) -> None:
    boat_id = _boat(client, "Melges 24")

    response = client.post(f"/v1/boats/{boat_id}/polar-sets/seed")

    assert response.status_code == 409
    detail = response.json()["detail"]
    assert "Melges 24" in detail
    assert "import a table" in detail


def test_the_lookup_survives_an_empty_type_and_the_points_read_in_order() -> None:
    assert class_table_of(None) is None
    assert class_table_of("") is None
    assert class_table_of("Melges 32") is None

    points = points_of(OLSON_25)
    assert points[0] == (OLSON_25.twa[0], OLSON_25.tws[0], OLSON_25.speeds[0][0])
    assert points[-1] == (OLSON_25.twa[-1], OLSON_25.tws[-1], OLSON_25.speeds[-1][-1])
    assert len(CLASS_TABLES) == 2
    assert points_of(SAN_JUAN_24)[-1] == (
        SAN_JUAN_24.twa[-1],
        SAN_JUAN_24.tws[-1],
        SAN_JUAN_24.speeds[-1][-1],
    )
