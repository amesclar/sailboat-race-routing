"""The generic boats every store starts with, each with its class table (SCRUM-947, SCRUM-972)."""

from collections.abc import Iterator

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, text

from app.class_tables import CLASS_TABLES, ESTIMATED_SOURCE
from app.config import Settings
from app.main import create_app
from app.seed import GENERIC_NAME, generic_boats, seed_generic_boats
from app.upgrade import OLD_ESTIMATED_SOURCE, rewrite_estimated_sources

HULLS = ["J/120", "San Juan 24", "Olson 25"]


@pytest.fixture
def application() -> Iterator[FastAPI]:
    app = create_app(Settings(environment="test"), url="sqlite:///:memory:")
    yield app
    app.state.session_factory.kw["bind"].dispose()


@pytest.fixture
def client(application: FastAPI) -> Iterator[TestClient]:
    with TestClient(application) as client:
        yield client


def test_a_fresh_store_lists_the_three_generic_boats(client: TestClient) -> None:
    boats = client.get("/v1/boats").json()

    assert [(boat["type"], boat["name"]) for boat in boats] == [
        (hull.type, GENERIC_NAME) for hull in generic_boats()
    ]
    assert [boat["type"] for boat in boats] == HULLS


def test_each_generic_boat_plans_from_its_own_class_table(client: TestClient) -> None:
    """SCRUM-972: the table is the hull's, and each boat reads its own class's numbers."""
    boats = {boat["type"]: boat for boat in client.get("/v1/boats").json()}

    for hull, boat in boats.items():
        sets = client.get(f"/v1/boats/{boat['id']}/polar-sets").json()
        assert len(sets) == 1, hull
        table = next(entry for entry in CLASS_TABLES if entry.hull == hull)
        assert sets[0]["name"] == table.table
        assert sets[0]["confidence"] == table.confidence
        assert sets[0]["source"] == table.source
        assert len(sets[0]["points"]) == len(table.points())
    # The two small classes say they are estimates, with no ORC, PHRF or certificate wording.
    for hull in ("San Juan 24", "Olson 25"):
        source = client.get(f"/v1/boats/{boats[hull]['id']}/polar-sets").json()[0]["source"]
        assert "estimate" in source
        for word in ("ORC", "PHRF", "ORR", "certificate"):
            assert word not in source


def test_the_old_class_source_wording_is_rewritten(application: FastAPI) -> None:
    """SCRUM-1213: a store carrying the old sentence reads the neutral one after boot."""
    engine: Engine = application.state.session_factory.kw["bind"]
    old = OLD_ESTIMATED_SOURCE.format(hull="San Juan 24")
    new = ESTIMATED_SOURCE.format(hull="San Juan 24")
    with engine.begin() as connection:
        connection.execute(
            text("UPDATE boat_types SET source = :old WHERE name = 'San Juan 24'"), {"old": old}
        )
        connection.execute(
            text("UPDATE polar_sets SET source = :old WHERE name = 'San Juan 24 class table'"),
            {"old": old},
        )

    assert rewrite_estimated_sources(engine) == ["boat_types.source", "polar_sets.source"]
    assert rewrite_estimated_sources(engine) == []

    with engine.begin() as connection:
        hull_source: str = connection.execute(
            text("SELECT source FROM boat_types WHERE name = 'San Juan 24'")
        ).scalar_one()
        table_source: str = connection.execute(
            text("SELECT source FROM polar_sets WHERE name = 'San Juan 24 class table'")
        ).scalar_one()
    assert hull_source == new
    assert table_source == new
    assert rewrite_estimated_sources(create_engine("sqlite://")) == []


def test_the_seed_adds_nothing_to_a_store_that_holds_the_hulls(
    application: FastAPI, client: TestClient
) -> None:
    with application.state.session_factory() as session:
        assert seed_generic_boats(session) == []
        session.commit()

    assert len(client.get("/v1/boats").json()) == len(HULLS)
    assert len(client.get("/v1/boat-types").json()) == len(HULLS)


def test_a_boat_a_crew_saved_is_kept_beside_the_generic_boats(client: TestClient) -> None:
    j120 = next(entry for entry in client.get("/v1/boat-types").json() if entry["name"] == "J/120")
    created = client.post(
        "/v1/boats", json={"name": "Margaret II", "boat_type_id": j120["id"]}
    ).json()

    boats = client.get("/v1/boats").json()

    assert created["id"] in [boat["id"] for boat in boats]
    assert len(boats) == len(HULLS) + 1


def test_a_table_a_crew_uploaded_is_not_replaced(application: FastAPI, client: TestClient) -> None:
    """A store that holds the hull keeps the table it has, uploaded or shipped."""
    boat = next(entry for entry in client.get("/v1/boats").json() if entry["type"] == "J/120")
    uploaded = client.post(
        f"/v1/boats/{boat['id']}/polar-sets",
        json={
            "name": "Margaret II measured",
            "source": "certificate.pdf",
            "confidence": "measured",
            "points": [
                {"twa_deg": 45.0, "tws_knots": 10.0, "speed_knots": 6.1},
                {"twa_deg": 90.0, "tws_knots": 10.0, "speed_knots": 7.4},
            ],
        },
    )
    assert uploaded.status_code == 201, uploaded.text

    with application.state.session_factory() as session:
        # The boat became its own hull, and it is still the generic boat for its class (SCRUM-1012).
        assert seed_generic_boats(session) == []
        session.commit()

    # The list stays at three: an upload never grows it.
    assert len(client.get("/v1/boats").json()) == len(HULLS)
    sets = client.get(f"/v1/boats/{boat['id']}/polar-sets").json()
    # The boat's differing table made it its own hull; the seed replaced neither table.
    assert [row["name"] for row in sets] == ["Margaret II measured"]
    assert sets[0]["confidence"] == "measured"
    hulls = {entry["name"]: entry for entry in client.get("/v1/boat-types").json()}
    assert "J/120" in hulls and "J/120 (Generic)" in hulls


def test_an_upload_on_a_generic_boat_does_not_grow_the_list(
    application: FastAPI, client: TestClient
) -> None:
    """SCRUM-1012: three uploads left six boats, because each one seeded a replacement."""
    for boat in client.get("/v1/boats").json():
        uploaded = client.post(
            f"/v1/boats/{boat['id']}/polar-sets",
            json={
                "name": f"{boat['type']} measured",
                "source": "certificate.pdf",
                "confidence": "measured",
                "points": [
                    {"twa_deg": 45.0, "tws_knots": 10.0, "speed_knots": 6.1},
                    {"twa_deg": 90.0, "tws_knots": 10.0, "speed_knots": 7.4},
                ],
            },
        )
        assert uploaded.status_code == 201, uploaded.text

    with application.state.session_factory() as session:
        assert seed_generic_boats(session) == []
        session.commit()

    assert len(client.get("/v1/boats").json()) == len(HULLS)


def test_a_hull_a_crew_edited_is_left_alone(application: FastAPI, client: TestClient) -> None:
    """A table a crew stored on the hull is not replaced by the shipped one."""
    hull = next(
        entry for entry in client.get("/v1/boat-types").json() if entry["name"] == "Olson 25"
    )
    response = client.put(
        f"/v1/boat-types/{hull['id']}",
        json={
            "name": "Olson 25",
            "loa_m": 7.62,
            "beam_m": 2.51,
            "draft_m": 1.37,
            "format": "csv",
            "data": "TWA,6,10\n40,4.00,5.00\n90,5.00,6.00\n",
            "source": "olson25.csv",
        },
    )
    assert response.status_code == 200, response.text

    with application.state.session_factory() as session:
        assert seed_generic_boats(session) == []
        session.commit()

    hull = next(
        entry for entry in client.get("/v1/boat-types").json() if entry["name"] == "Olson 25"
    )
    assert hull["source"] == "olson25.csv"
