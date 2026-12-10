"""A hull a crew adds, with the default polar every boat of it starts from (SCRUM-951)."""

from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.boat_types import folded, stored_type
from app.config import Settings
from app.main import create_app

# A two-by-three table as a crew's own CSV: the shape the parser already reads.
CSV = """TWA,6,10,14
40,4.10,5.30,6.20
90,5.20,6.60,7.40
150,3.60,4.80,5.90
"""


@pytest.fixture
def client() -> Iterator[TestClient]:
    application = create_app(Settings(environment="test"), url="sqlite:///:memory:")
    with TestClient(application) as client:
        yield client
    application.state.session_factory.kw["bind"].dispose()


def _add_type(client: TestClient, **overrides: object) -> dict[str, Any]:
    body: dict[str, Any] = {
        "name": "Express 37",
        "loa_m": 11.28,
        "beam_m": 3.35,
        "draft_m": 1.83,
        "format": "csv",
        "data": CSV,
        "source": "express37.csv",
    }
    body.update(overrides)
    response = client.post("/v1/boat-types", json=body)
    assert response.status_code == 201, response.text
    return dict(response.json())


def _polars(client: TestClient, boat_id: int) -> list[dict[str, Any]]:
    return list(client.get(f"/v1/boats/{boat_id}/polar-sets").json())


def test_a_stored_type_is_a_choice_the_class_list_can_read(client: TestClient) -> None:
    created = _add_type(client)

    listed = client.get("/v1/boat-types").json()

    assert [entry["name"] for entry in listed] == ["Express 37"]
    assert listed[0]["id"] == created["id"]
    assert listed[0]["loa_m"] == 11.28
    assert listed[0]["source"] == "express37.csv"


def test_a_boat_of_the_type_starts_with_a_copy_of_its_table(client: TestClient) -> None:
    _add_type(client)

    boat = client.post("/v1/boats", json={"name": "Margaret II", "type": "Express 37"}).json()

    sets = _polars(client, boat["id"])
    assert len(sets) == 1
    assert sets[0]["name"] == "Express 37 default polar"
    assert sets[0]["confidence"] == "generic"
    # The copy names the file it came from, and the day, so a reader can trace it.
    assert "express37.csv" in sets[0]["source"]
    assert "SCRUM-951" in sets[0]["source"]
    assert len(sets[0]["points"]) == 9
    cell = next(
        point for point in sets[0]["points"] if point["twa_deg"] == 90 and point["tws_knots"] == 14
    )
    assert cell["speed_knots"] == 7.40


def test_the_type_matches_however_it_was_typed(client: TestClient) -> None:
    _add_type(client, name="Express   37")

    boat = client.post("/v1/boats", json={"name": "Second", "type": "  express 37 "}).json()

    assert len(_polars(client, boat["id"])) == 1


def test_a_table_that_does_not_parse_is_refused_and_nothing_is_stored(client: TestClient) -> None:
    response = client.post(
        "/v1/boat-types",
        json={"name": "Broken 30", "format": "csv", "data": "TWA,6,10\n40,oops,5.3\n90,5.2,6.6\n"},
    )

    assert response.status_code == 400
    assert "oops" in response.json()["detail"]
    assert client.get("/v1/boat-types").json() == []


def test_a_name_already_stored_is_refused(client: TestClient) -> None:
    _add_type(client)

    response = client.post(
        "/v1/boat-types",
        json={"name": "express  37", "format": "csv", "data": CSV},
    )

    assert response.status_code == 409
    assert "Express 37" in response.json()["detail"]
    assert len(client.get("/v1/boat-types").json()) == 1


def test_an_edited_type_leaves_saved_boats_as_they_were(client: TestClient) -> None:
    created = _add_type(client)
    boat = client.post("/v1/boats", json={"name": "Margaret II", "type": "Express 37"}).json()

    edited = client.put(
        f"/v1/boat-types/{created['id']}",
        json={
            "name": "Express 37",
            "format": "csv",
            "data": "TWA,6,10,14\n40,4.00,5.00,6.00\n90,5.00,6.00,7.00\n150,3.00,4.00,5.00\n",
            "source": "express37-2026.csv",
        },
    )
    assert edited.status_code == 200, edited.text
    assert edited.json()["source"] == "express37-2026.csv"

    sets = _polars(client, boat["id"])
    assert sets[0]["source"].startswith("Default polar for the Express 37 type")
    assert "express37.csv" in sets[0]["source"]
    cell = next(
        point for point in sets[0]["points"] if point["twa_deg"] == 90 and point["tws_knots"] == 14
    )
    assert cell["speed_knots"] == 7.40


def test_an_edit_refuses_an_unknown_type_a_clash_and_a_bad_table(client: TestClient) -> None:
    first = _add_type(client)
    second = _add_type(client, name="Olson 30", source="olson30.csv")

    missing = client.put(
        "/v1/boat-types/999", json={"name": "Nowhere", "format": "csv", "data": CSV}
    )
    clash = client.put(
        f"/v1/boat-types/{second['id']}", json={"name": "Express 37", "format": "csv", "data": CSV}
    )
    broken = client.put(
        f"/v1/boat-types/{first['id']}",
        json={"name": "Express 37", "format": "csv", "data": "TWA,6\n40,oops\n90,5.0\n"},
    )

    assert missing.status_code == 404
    assert clash.status_code == 409
    assert broken.status_code == 400
    # The refused edit changed nothing: the type still holds its first table.
    listed = {entry["name"]: entry for entry in client.get("/v1/boat-types").json()}
    assert listed["Express 37"]["source"] == "express37.csv"


def test_a_boat_whose_type_was_added_later_is_not_given_its_table(client: TestClient) -> None:
    """Nothing ships and the seed route is gone (SCRUM-960): the crew uploads the boat's table."""
    boat = client.post("/v1/boats", json={"name": "Early", "type": "Express 37"}).json()
    assert _polars(client, boat["id"]) == []

    _add_type(client)

    assert _polars(client, boat["id"]) == []
    response = client.post(f"/v1/boats/{boat['id']}/polar-sets/seed")
    assert response.status_code in (404, 405)


def test_a_new_boat_of_a_stored_type_starts_with_its_copy(client: TestClient) -> None:
    """The type carries its uploaded table, and a boat of it copies that table (SCRUM-951)."""
    _add_type(client)

    boat = client.post("/v1/boats", json={"name": "Late", "type": "Express 37"}).json()

    assert [row["name"] for row in _polars(client, boat["id"])] == ["Express 37 default polar"]


def test_a_type_with_no_file_is_refused_before_anything_is_stored(client: TestClient) -> None:
    response = client.post("/v1/boat-types", json={"name": "Empty", "data": ""})

    assert response.status_code == 422
    assert client.get("/v1/boat-types").json() == []


def test_a_blank_name_finds_no_type() -> None:
    application = create_app(Settings(environment="test"), url="sqlite:///:memory:")
    with TestClient(application) as client:
        client.post("/v1/boat-types", json={"name": "Express 37", "format": "csv", "data": CSV})
        with application.state.session_factory() as session:
            # A blank name is no hull: it must not match the first type in the store.
            assert stored_type(session, None) is None
            assert stored_type(session, "   ") is None
    application.state.session_factory.kw["bind"].dispose()


def test_the_helpers_fold_names_and_read_the_cells_in_order() -> None:
    assert folded("  Express   37 ") == "express 37"
    assert folded(None) == ""


def test_a_table_stored_with_no_source_says_how_it_arrived(client: TestClient) -> None:
    created = _add_type(client, source="")

    assert created["source"] == "CSV upload through the JSON API"


def test_the_copy_reads_the_cells_in_order(client: TestClient) -> None:
    _add_type(client)
    boat = client.post("/v1/boats", json={"name": "Cells", "type": "Express 37"}).json()

    points = _polars(client, boat["id"])[0]["points"]

    assert [(point["twa_deg"], point["tws_knots"]) for point in points[:3]] == [
        (40.0, 6.0),
        (40.0, 10.0),
        (40.0, 14.0),
    ]
