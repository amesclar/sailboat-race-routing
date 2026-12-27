"""Assigning an existing polar table to a boat type and editing its speeds (SCRUM-1363)."""

from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from tests.boat_helpers import add_boat

# A three-by-two table as the polar picker's table editor sends it.
POINTS = [
    {"twa_deg": 30.0, "tws_knots": 6.0, "speed_knots": 3.0},
    {"twa_deg": 30.0, "tws_knots": 10.0, "speed_knots": 4.0},
    {"twa_deg": 90.0, "tws_knots": 6.0, "speed_knots": 5.0},
    {"twa_deg": 90.0, "tws_knots": 10.0, "speed_knots": 6.5},
]


@pytest.fixture
def client() -> Iterator[TestClient]:
    application = create_app(Settings(environment="test"), url="sqlite:///:memory:")
    with TestClient(application) as client:
        yield client
    application.state.session_factory.kw["bind"].dispose()


def _add_type(client: TestClient, name: str, **extra: object) -> dict[str, Any]:
    response = client.post("/v1/boat-types", json={"name": name, **extra})
    assert response.status_code == 201, response.text
    return dict(response.json())


def _add_polar(client: TestClient, name: str = "Measured table") -> dict[str, Any]:
    """A polar table owned by a scratch boat type, to be assigned to another type."""
    hull = _add_type(client, f"{name} owner")
    response = client.post(
        f"/v1/boat-types/{hull['id']}/polar-sets/import",
        json={
            "name": name,
            "format": "csv",
            "data": "TWA,6,10\n30,3.0,4.0\n90,5.0,6.5\n",
            "source": "certificate.csv",
            "confidence": "measured",
        },
    )
    assert response.status_code == 201, response.text
    return dict(response.json())


def test_a_type_can_be_created_with_an_existing_polar(client: TestClient) -> None:
    polar = _add_polar(client)
    owner = polar["boat_type_id"]

    hull = _add_type(
        client,
        "Express 37",
        loa_m=11.28,
        polar_set_id=polar["id"],
        source="picked from the list",
    )

    assert hull["polar_set_id"] == polar["id"]
    assert hull["polar_name"] == "Measured table"
    assert hull["source"] == "picked from the list"
    listed = {entry["id"]: entry for entry in client.get("/v1/boat-types").json()}
    assert listed[hull["id"]]["polar_set_id"] == polar["id"]
    assert listed[owner]["polar_set_id"] is None
    boat = add_boat(client, "Margaret II", "Express 37")
    sets = client.get(f"/v1/boats/{boat['id']}/polar-sets").json()
    assert [row["id"] for row in sets] == [polar["id"]]


def test_a_type_with_no_polar_has_no_polar_fields(client: TestClient) -> None:
    hull = _add_type(client, "No table yet")

    assert hull["polar_set_id"] is None
    assert hull["polar_name"] is None


def test_an_unknown_polar_is_refused_on_create(client: TestClient) -> None:
    response = client.post("/v1/boat-types", json={"name": "Broken 30", "polar_set_id": 999})

    assert response.status_code == 422
    assert "polar set 999" in response.json()["detail"]
    assert "Broken 30" not in [entry["name"] for entry in client.get("/v1/boat-types").json()]


def test_a_type_takes_a_file_or_an_existing_polar_not_both(client: TestClient) -> None:
    polar = _add_polar(client)

    response = client.post(
        "/v1/boat-types",
        json={
            "name": "Both 40",
            "data": "TWA,6\n30,3.0\n",
            "polar_set_id": polar["id"],
        },
    )

    assert response.status_code == 422


def test_editing_a_type_assigns_another_polar_and_reads_its_speeds(client: TestClient) -> None:
    first = _add_polar(client, "First table")
    second = _add_polar(client, "Second table")
    hull = _add_type(client, "Express 37", polar_set_id=first["id"])
    boat = add_boat(client, "Margaret II", "Express 37")

    edited = client.put(
        f"/v1/boat-types/{hull['id']}",
        json={"name": "Express 37", "polar_set_id": second["id"]},
    )

    assert edited.status_code == 200, edited.text
    assert edited.json()["polar_set_id"] == second["id"]
    assert edited.json()["polar_name"] == "Second table"
    # The type carries one table: the old polar row is gone, the new one is the boat's table.
    sets = client.get(f"/v1/boats/{boat['id']}/polar-sets").json()
    assert [row["id"] for row in sets] == [second["id"]]
    gone = client.put(
        f"/v1/boat-types/{hull['id']}",
        json={"name": "Express 37", "polar_set_id": first["id"]},
    )
    assert gone.status_code == 422
    speed = client.get(
        f"/v1/boats/{boat['id']}/polar-sets/{second['id']}/speed",
        params={"twa": 90, "tws": 10},
    )
    assert speed.status_code == 200
    assert speed.json()["speed_knots"] == 6.5


def test_editing_a_type_with_its_own_polar_changes_nothing(client: TestClient) -> None:
    polar = _add_polar(client)
    hull = _add_type(client, "Express 37", polar_set_id=polar["id"])

    edited = client.put(
        f"/v1/boat-types/{hull['id']}",
        json={"name": "Express 38", "polar_set_id": polar["id"]},
    )

    assert edited.status_code == 200, edited.text
    assert edited.json()["name"] == "Express 38"
    assert edited.json()["polar_set_id"] == polar["id"]
    sets = client.get(f"/v1/boat-types/{hull['id']}/polar-sets").json()
    assert [row["id"] for row in sets] == [polar["id"]]


def test_an_unknown_polar_is_refused_on_edit_and_the_type_stays(client: TestClient) -> None:
    polar = _add_polar(client)
    hull = _add_type(client, "Express 37", polar_set_id=polar["id"])

    response = client.put(
        f"/v1/boat-types/{hull['id']}",
        json={"name": "Renamed 37", "polar_set_id": 999},
    )

    assert response.status_code == 422
    listed = {entry["id"]: entry for entry in client.get("/v1/boat-types").json()}
    assert listed[hull["id"]]["name"] == "Express 37"
    assert listed[hull["id"]]["polar_set_id"] == polar["id"]


def test_the_speeds_of_a_polar_table_can_be_replaced(client: TestClient) -> None:
    polar = _add_polar(client)
    boat = add_boat(client, "Margaret II", "Measured table owner")
    before = client.get(f"/v1/boats/{boat['id']}/polar-sets").json()[0]
    assert before["confidence"] == "measured"
    assert before["source"] == "certificate.csv"
    assert before["version"] == 1

    edited = client.put(f"/v1/polar-sets/{polar['id']}", json={"points": POINTS})

    assert edited.status_code == 200, edited.text
    body = edited.json()
    assert body["id"] == polar["id"]
    assert body["version"] == 2
    assert body["confidence"] == "measured"
    assert body["source"] == "certificate.csv"
    assert len(body["points"]) == 4
    speed = client.get(
        f"/v1/boats/{boat['id']}/polar-sets/{polar['id']}/speed",
        params={"twa": 30, "tws": 10},
    )
    assert speed.json()["speed_knots"] == 4.0


def test_unknown_polar_table_is_not_found(client: TestClient) -> None:
    response = client.put("/v1/polar-sets/999", json={"points": POINTS})

    assert response.status_code == 404
    assert "polar set 999" in response.json()["detail"]


def test_a_table_with_a_gap_is_refused_and_the_old_speeds_stay(client: TestClient) -> None:
    polar = _add_polar(client)
    points = [point for point in POINTS if point["twa_deg"] != 90.0 or point["tws_knots"] != 10.0]

    response = client.put(f"/v1/polar-sets/{polar['id']}", json={"points": points})

    assert response.status_code == 400
    assert "full grid" in response.json()["detail"]
    sets = client.get(f"/v1/boat-types/{polar['boat_type_id']}/polar-sets").json()
    assert sets[0]["points"] == [
        {"twa_deg": 30.0, "tws_knots": 6.0, "speed_knots": 3.0},
        {"twa_deg": 30.0, "tws_knots": 10.0, "speed_knots": 4.0},
        {"twa_deg": 90.0, "tws_knots": 6.0, "speed_knots": 5.0},
        {"twa_deg": 90.0, "tws_knots": 10.0, "speed_knots": 6.5},
    ]


def test_a_table_with_a_repeated_cell_is_refused(client: TestClient) -> None:
    polar = _add_polar(client)

    response = client.put(
        f"/v1/polar-sets/{polar['id']}",
        json={"points": [POINTS[0], POINTS[0]]},
    )

    assert response.status_code == 400
    assert "one per cell" in response.json()["detail"]


def test_an_empty_table_is_refused(client: TestClient) -> None:
    polar = _add_polar(client)

    response = client.put(f"/v1/polar-sets/{polar['id']}", json={"points": []})

    assert response.status_code == 422
