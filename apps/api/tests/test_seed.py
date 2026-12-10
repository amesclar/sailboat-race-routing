"""The generic boats every store starts with (SCRUM-947)."""

from collections.abc import Iterator

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.seed import GENERIC_BOATS, GENERIC_NAME, seed_generic_boats


@pytest.fixture
def application() -> Iterator[FastAPI]:
    app = create_app(Settings(environment="test"), url="sqlite:///:memory:")
    yield app
    app.state.session_factory.kw["bind"].dispose()


@pytest.fixture
def client(application: FastAPI) -> Iterator[TestClient]:
    with TestClient(application) as client:
        yield client


def test_a_fresh_store_lists_one_generic_boat(client: TestClient) -> None:
    boats = client.get("/v1/boats").json()

    assert [(boat["type"], boat["name"]) for boat in boats] == [
        (hull.type, GENERIC_NAME) for hull in GENERIC_BOATS
    ]
    # The boat starts with the one table this build ships, so a plan can be made at once.
    for boat in boats:
        sets = client.get(f"/v1/boats/{boat['id']}/polar-sets").json()
        assert len(sets) == 1


def test_the_generic_boat_carries_the_generic_table(client: TestClient) -> None:
    """No class baseline ships (SCRUM-943): the one table is the generic J/120 estimate."""
    boats = client.get("/v1/boats").json()

    assert [boat["type"] for boat in boats] == ["J/120"]
    sets = client.get(f"/v1/boats/{boats[0]['id']}/polar-sets").json()
    assert (sets[0]["name"], sets[0]["confidence"]) == ("J/120 generic", "generic")


def test_the_seed_adds_nothing_to_a_store_that_holds_the_hull(
    application: FastAPI, client: TestClient
) -> None:
    with application.state.session_factory() as session:
        assert seed_generic_boats(session) == []
        session.commit()

    assert len(client.get("/v1/boats").json()) == len(GENERIC_BOATS)


def test_a_boat_a_crew_saved_is_kept_beside_the_generic_boats(client: TestClient) -> None:
    created = client.post("/v1/boats", json={"name": "Margaret II", "type": "J/120"}).json()

    boats = client.get("/v1/boats").json()

    assert created["id"] in [boat["id"] for boat in boats]
    assert len(boats) == len(GENERIC_BOATS) + 1
