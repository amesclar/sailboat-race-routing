"""The boat's hull: stored with it, read in its label, and added to a database made before it.

SCRUM-676 added `boat_profiles.type`. The store lives on a volume, so the first half of this file is
the API's contract and the second is the startup conversion that gives an older database the column.
"""

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session

from app.config import Settings
from app.main import create_app
from app.models import Base, BoatProfile
from app.upgrade import add_missing_columns

# The table as the build before SCRUM-676 made it: no `type` column at all.
OLD_BOAT_TABLE = """
CREATE TABLE boat_profiles (
    id INTEGER NOT NULL,
    name VARCHAR(120) NOT NULL,
    loa_m FLOAT,
    beam_m FLOAT,
    draft_m FLOAT,
    version INTEGER NOT NULL,
    created_at DATETIME NOT NULL,
    PRIMARY KEY (id)
)
"""


@pytest.fixture
def client() -> Iterator[TestClient]:
    application = create_app(Settings(environment="test"), url="sqlite:///:memory:")
    with TestClient(application) as client:
        yield client
    application.state.session_factory.kw["bind"].dispose()


def test_a_boat_saved_without_a_type_is_the_class_boat(client: TestClient) -> None:
    """The field is optional, and an older caller that never sent it still names a hull."""
    response = client.post("/v1/boats", json={"name": "Margaret II"})

    assert response.status_code == 201
    assert response.json()["type"] == "J/120"


def test_a_boat_keeps_the_type_it_was_saved_with(client: TestClient) -> None:
    """The hull travels with the boat, through creation, the list and an edit."""
    created = client.post("/v1/boats", json={"name": "Ariel", "type": "J/105"}).json()

    assert created["type"] == "J/105"
    listed = next(item for item in client.get("/v1/boats").json() if item["id"] == created["id"])
    assert listed["type"] == "J/105"

    edited = client.patch(f"/v1/boats/{created['id']}", json={"type": "J/109"})
    assert edited.status_code == 200
    assert edited.json()["type"] == "J/109"


def _old_database(path: str) -> Engine:
    engine = create_engine(path)
    with engine.begin() as connection:
        connection.execute(text(OLD_BOAT_TABLE))
        connection.execute(
            text(
                "INSERT INTO boat_profiles (id, name, version, created_at) "
                "VALUES (1, 'Margaret II', 1, '2026-12-01 10:00:00')"
            )
        )
    return engine


def test_a_database_made_before_the_column_gets_it_with_the_class_hull(tmp_path: Path) -> None:
    """The boats already stored read as the class boat rather than failing to load."""
    engine = _old_database(f"sqlite:///{tmp_path / 'old.db'}")

    assert add_missing_columns(engine) == ["boat_profiles.type"]

    with Session(engine) as session:
        boat = session.get(BoatProfile, 1)
        assert boat is not None
        assert boat.type == "J/120"


def test_a_database_that_already_has_the_column_is_left_alone(tmp_path: Path) -> None:
    """A second start adds nothing, so the conversion is safe on every boot."""
    engine = create_engine(f"sqlite:///{tmp_path / 'current.db'}")
    Base.metadata.create_all(engine)

    assert add_missing_columns(engine) == []


def test_a_database_with_no_boat_table_is_left_alone(tmp_path: Path) -> None:
    """`create_all` makes a fresh table with the column, so there is nothing to convert."""
    engine = create_engine(f"sqlite:///{tmp_path / 'empty.db'}")

    assert add_missing_columns(engine) == []
