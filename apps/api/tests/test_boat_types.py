"""A hull a crew adds, with the polar table every boat of it reads (SCRUM-951, SCRUM-973)."""

from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.boat_types import folded, stored_type
from app.config import Settings
from app.main import create_app
from tests.boat_helpers import add_boat

# A two-by-three table as a crew's own CSV: the shape the parser already reads.
CSV = """TWA,6,10,14
40,4.10,5.30,6.20
90,5.20,6.60,7.40
150,3.60,4.80,5.90
"""

# The same shape with different numbers, for a boat whose own table differs.
OTHER_CSV = """TWA,6,10,14
40,4.00,5.00,6.00
90,5.00,6.00,7.00
150,3.00,4.00,5.00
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


def _boat(client: TestClient, name: str, hull: str = "Express 37") -> dict[str, Any]:
    return add_boat(client, name, hull)


def _polars(client: TestClient, boat_id: int) -> list[dict[str, Any]]:
    return list(client.get(f"/v1/boats/{boat_id}/polar-sets").json())


def _cell(sets: list[dict[str, Any]], twa: float, tws: float) -> float:
    points = sets[0]["points"]
    return float(
        next(
            point["speed_knots"]
            for point in points
            if point["twa_deg"] == twa and point["tws_knots"] == tws
        )
    )


def test_a_stored_type_is_a_choice_the_class_list_can_read(client: TestClient) -> None:
    created = _add_type(client)

    listed = [
        entry for entry in client.get("/v1/boat-types").json() if entry["name"] == "Express 37"
    ]

    assert len(listed) == 1
    assert listed[0]["id"] == created["id"]
    assert listed[0]["loa_m"] == 11.28
    assert listed[0]["source"] == "express37.csv"


def test_the_hull_owns_the_table_and_its_id_is_the_one_a_boat_reads(client: TestClient) -> None:
    hull = _add_type(client)

    boat = _boat(client, "Margaret II")

    sets = _polars(client, boat["id"])
    assert len(sets) == 1
    assert sets[0]["boat_type_id"] == hull["id"]
    assert sets[0]["name"] == "Express 37 polar"
    assert sets[0]["confidence"] == "generic"
    assert sets[0]["source"] == "express37.csv"
    assert len(sets[0]["points"]) == 9
    assert _cell(sets, 90, 14) == 7.40
    # The hull's own route reads the same row (SCRUM-973).
    assert [row["id"] for row in client.get(f"/v1/boat-types/{hull['id']}/polar-sets").json()] == [
        sets[0]["id"]
    ]


def test_two_boats_of_one_hull_read_one_table(client: TestClient) -> None:
    """SCRUM-973: the table is the hull's, so two J/120s do not hold two copies that drift."""
    hull = _add_type(client)
    first = _boat(client, "Boat A")
    second = _boat(client, "Boat B")

    one = _polars(client, first["id"])
    two = _polars(client, second["id"])

    assert [row["id"] for row in one] == [row["id"] for row in two]
    assert one[0]["boat_type_id"] == hull["id"]


def test_a_change_to_the_hull_table_shows_on_every_boat_of_it(client: TestClient) -> None:
    hull = _add_type(client)
    first = _boat(client, "Boat A")
    second = _boat(client, "Boat B")
    table_id = _polars(client, first["id"])[0]["id"]

    edited = client.put(
        f"/v1/boat-types/{hull['id']}",
        json={
            "name": "Express 37",
            "format": "csv",
            "data": OTHER_CSV,
            "source": "express37-2026.csv",
        },
    )
    assert edited.status_code == 200, edited.text

    for boat in (first, second):
        sets = _polars(client, boat["id"])
        # The same row is updated, so a boat that named it before the edit still names it.
        assert [row["id"] for row in sets] == [table_id]
        assert sets[0]["source"] == "express37-2026.csv"
        assert _cell(sets, 90, 14) == 7.00


def test_a_hulls_table_can_be_imported_on_the_hull_itself(client: TestClient) -> None:
    hull = _add_type(client)
    boat = _boat(client, "Margaret II")

    response = client.post(
        f"/v1/boat-types/{hull['id']}/polar-sets/import",
        json={
            "name": "Express 37 measured",
            "format": "csv",
            "data": OTHER_CSV,
            "source": "certificate.csv",
            "confidence": "measured",
        },
    )

    assert response.status_code == 201, response.text
    assert response.json()["confidence"] == "measured"
    sets = _polars(client, boat["id"])
    assert sets[0]["name"] == "Express 37 measured"
    assert _cell(sets, 90, 14) == 7.00
    missing = client.post(
        "/v1/boat-types/999/polar-sets/import",
        json={"name": "Nowhere", "format": "csv", "data": CSV},
    )
    assert missing.status_code == 404


def test_a_boat_keeps_its_own_sails_while_reading_the_hull_table(client: TestClient) -> None:
    _add_type(client)
    first = _boat(client, "Boat A")
    second = _boat(client, "Boat B")

    added = client.post(f"/v1/boats/{first['id']}/sails", json={"name": "Code 0"})
    assert added.status_code == 201, added.text

    sails_a = [sail["name"] for sail in client.get(f"/v1/boats/{first['id']}").json()["sails"]]
    sails_b = [sail["name"] for sail in client.get(f"/v1/boats/{second['id']}").json()["sails"]]
    assert "Code 0" in sails_a
    assert "Code 0" not in sails_b
    assert [row["id"] for row in _polars(client, first["id"])] == [
        row["id"] for row in _polars(client, second["id"])
    ]


def test_a_boat_whose_own_table_differs_becomes_its_own_hull(client: TestClient) -> None:
    """The owner's decision: the boat gets a hull named `<Type> (boat name)`, never an override."""
    _add_type(client)
    boat = _boat(client, "Margaret II")

    response = client.post(
        f"/v1/boats/{boat['id']}/polar-sets/import",
        json={
            "name": "Margaret II measured",
            "format": "csv",
            "data": OTHER_CSV,
            "source": "margaret-ii.csv",
            "confidence": "measured",
        },
    )

    assert response.status_code == 201, response.text
    assert response.json()["name"] == "Margaret II measured"
    moved = client.get(f"/v1/boats/{boat['id']}").json()
    assert moved["type"] == "Express 37 (Margaret II)"
    hulls = {entry["name"]: entry for entry in client.get("/v1/boat-types").json()}
    assert {"Express 37", "Express 37 (Margaret II)"} <= set(hulls)
    assert response.json()["boat_type_id"] == hulls["Express 37 (Margaret II)"]["id"]
    # The class table is untouched, so the next boat still reads it.
    second = _boat(client, "Boat B", "Express 37")
    assert _polars(client, second["id"])[0]["source"] == "express37.csv"


def test_a_table_equal_to_the_hulls_is_stored_once(client: TestClient) -> None:
    _add_type(client)
    first = _boat(client, "Boat A")
    second = _boat(client, "Boat B")
    table_id = _polars(client, first["id"])[0]["id"]

    response = client.post(
        f"/v1/boats/{second['id']}/polar-sets/import",
        json={"name": "Same numbers", "format": "csv", "data": CSV, "confidence": "measured"},
    )

    assert response.status_code == 201, response.text
    assert response.json()["id"] == table_id
    # No second hull with this name, and the boat still reads its class's table.
    express = [
        entry
        for entry in client.get("/v1/boat-types").json()
        if entry["name"].startswith("Express")
    ]
    assert len(express) == 1
    assert client.get(f"/v1/boats/{second['id']}").json()["type"] == "Express 37"
    assert client.get(f"/v1/boats/{second['id']}").json()["type"] == "Express 37"


def test_a_boat_of_a_hull_with_no_table_uploads_the_first_one(
    client: TestClient,
) -> None:
    """A hull no crew stored takes the first table uploaded from its boat."""
    boat = _boat(client, "Margaret II", "J/105")

    assert _polars(client, boat["id"]) == []
    response = client.post(
        f"/v1/boats/{boat['id']}/polar-sets/import",
        json={"name": "J/105 polar", "format": "csv", "data": CSV, "confidence": "measured"},
    )

    assert response.status_code == 201, response.text
    assert client.get(f"/v1/boats/{boat['id']}").json()["type"] == "J/105"
    assert "J/105" in [entry["name"] for entry in client.get("/v1/boat-types").json()]
    assert len(_polars(client, boat["id"])) == 1


def test_the_type_matches_however_it_was_typed(client: TestClient) -> None:
    _add_type(client, name="Express   37")

    boat = _boat(client, "Second", "  express 37 ")

    assert len(_polars(client, boat["id"])) == 1


def test_a_table_that_does_not_parse_is_refused_and_nothing_is_stored(client: TestClient) -> None:
    response = client.post(
        "/v1/boat-types",
        json={"name": "Broken 30", "format": "csv", "data": "TWA,6,10\n40,oops,5.3\n90,5.2,6.6\n"},
    )

    assert response.status_code == 400
    assert "oops" in response.json()["detail"]
    assert "Broken 30" not in [entry["name"] for entry in client.get("/v1/boat-types").json()]


def test_a_name_already_stored_is_refused(client: TestClient) -> None:
    _add_type(client)

    response = client.post(
        "/v1/boat-types",
        json={"name": "express  37", "format": "csv", "data": CSV},
    )

    assert response.status_code == 409
    assert "Express 37" in response.json()["detail"]
    assert [
        entry["name"]
        for entry in client.get("/v1/boat-types").json()
        if entry["name"] == "Express 37"
    ] == ["Express 37"]


def test_a_boat_linked_to_a_type_with_no_table_reads_it_when_it_arrives(
    client: TestClient,
) -> None:
    """A type may exist with no table (SCRUM-1206); its boats read the table once it is loaded."""
    hull = client.post("/v1/boat-types", json={"name": "Express 37"}).json()
    boat = client.post("/v1/boats", json={"name": "Early", "boat_type_id": hull["id"]}).json()
    assert _polars(client, boat["id"]) == []

    loaded = client.put(
        f"/v1/boat-types/{hull['id']}",
        json={"name": "Express 37", "format": "csv", "data": CSV, "source": "express37.csv"},
    )
    assert loaded.status_code == 200, loaded.text

    assert [row["name"] for row in _polars(client, boat["id"])] == ["Express 37 polar"]
    response = client.post(f"/v1/boats/{boat['id']}/polar-sets/seed")
    assert response.status_code in (404, 405)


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
    assert listed["Olson 30"]["source"] == "olson30.csv"


def test_a_type_with_no_file_is_refused_before_anything_is_stored(client: TestClient) -> None:
    response = client.post("/v1/boat-types", json={"name": "Empty", "data": ""})

    assert response.status_code == 422
    assert "Empty" not in [entry["name"] for entry in client.get("/v1/boat-types").json()]


def test_a_blank_name_finds_no_type() -> None:
    application = create_app(Settings(environment="test"), url="sqlite:///:memory:")
    with TestClient(application) as client:
        client.post("/v1/boat-types", json={"name": "Express 37", "format": "csv", "data": CSV})
        with application.state.session_factory() as session:
            # A blank name is no hull: it must not match the first type in the store.
            assert stored_type(session, None) is None
            assert stored_type(session, "   ") is None
    application.state.session_factory.kw["bind"].dispose()


def test_the_helpers_fold_names() -> None:
    assert folded("  Express   37 ") == "express 37"
    assert folded(None) == ""


def test_a_table_stored_with_no_source_says_how_it_arrived(client: TestClient) -> None:
    created = _add_type(client, source="")

    assert created["source"] == "CSV upload through the JSON API"


def test_the_hull_table_reads_the_cells_in_order(client: TestClient) -> None:
    _add_type(client)
    boat = _boat(client, "Cells")

    points = _polars(client, boat["id"])[0]["points"]

    assert [(point["twa_deg"], point["tws_knots"]) for point in points[:3]] == [
        (40.0, 6.0),
        (40.0, 10.0),
        (40.0, 14.0),
    ]
