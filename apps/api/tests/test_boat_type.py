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

from app.boat_types import stored_type
from app.config import Settings
from app.main import create_app
from app.models import Base, BoatProfile
from app.upgrade import add_boat_tuning_and_type_link, add_missing_columns, move_polars_to_hulls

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


def test_a_boat_needs_a_stored_type(client: TestClient) -> None:
    """The boat links to a stored boat type by id; without it the body is refused (SCRUM-1206)."""
    response = client.post("/v1/boats", json={"name": "Margaret II"})

    assert response.status_code == 422
    missing = client.post("/v1/boats", json={"name": "Margaret II", "boat_type_id": 9999})
    assert missing.status_code == 422
    assert "boat type 9999 not found" in missing.text


def test_a_boat_keeps_the_type_it_was_saved_with(client: TestClient) -> None:
    """The type link travels with the boat, through creation, the list and an edit."""
    j105 = client.post("/v1/boat-types", json={"name": "J/105"}).json()
    created = client.post("/v1/boats", json={"name": "Ariel", "boat_type_id": j105["id"]}).json()

    assert created["type"] == "J/105"
    assert created["boat_type_id"] == j105["id"]
    listed = next(item for item in client.get("/v1/boats").json() if item["id"] == created["id"])
    assert listed["type"] == "J/105"

    j109 = client.post("/v1/boat-types", json={"name": "J/109"}).json()
    edited = client.patch(f"/v1/boats/{created['id']}", json={"boat_type_id": j109["id"]})
    assert edited.status_code == 200
    assert edited.json()["type"] == "J/109"
    assert edited.json()["boat_type_id"] == j109["id"]
    refused = client.patch(f"/v1/boats/{created['id']}", json={"boat_type_id": 9999})
    assert refused.status_code == 422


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
    # The tuning columns and the link follow (SCRUM-1206) before the row is read through the ORM.
    add_boat_tuning_and_type_link(engine)

    with Session(engine) as session:
        boat = session.get(BoatProfile, 1)
        assert boat is not None
        assert boat.type == "J/120"
        assert (boat.adjustment_factor, boat.change_margin) == (1.0, 0.02)
        assert (boat.sail_change_penalty_seconds, boat.tack_gybe_penalty_seconds) == (90, 15)


def test_a_database_that_already_has_the_column_is_left_alone(tmp_path: Path) -> None:
    """A second start adds nothing, so the conversion is safe on every boot."""
    engine = create_engine(f"sqlite:///{tmp_path / 'current.db'}")
    Base.metadata.create_all(engine)

    assert add_missing_columns(engine) == []


def test_a_database_with_no_boat_table_is_left_alone(tmp_path: Path) -> None:
    """`create_all` makes a fresh table with the column, so there is nothing to convert."""
    engine = create_engine(f"sqlite:///{tmp_path / 'empty.db'}")

    assert add_missing_columns(engine) == []


# The tables as the build before SCRUM-973 made them: the polar set names a boat, not a hull.
OLD_POLAR_TABLES = """
CREATE TABLE boat_types (
    id INTEGER NOT NULL,
    name VARCHAR(40) NOT NULL,
    loa_m FLOAT,
    beam_m FLOAT,
    draft_m FLOAT,
    source VARCHAR(240) NOT NULL,
    created_at DATETIME NOT NULL,
    PRIMARY KEY (id),
    UNIQUE (name)
);
CREATE TABLE boat_type_points (
    id INTEGER NOT NULL,
    boat_type_id INTEGER NOT NULL,
    twa_deg FLOAT NOT NULL,
    tws_knots FLOAT NOT NULL,
    speed_knots FLOAT NOT NULL,
    PRIMARY KEY (id)
);
CREATE TABLE polar_sets (
    id INTEGER NOT NULL,
    boat_profile_id INTEGER NOT NULL,
    name VARCHAR(120) NOT NULL,
    source VARCHAR(240) NOT NULL,
    confidence VARCHAR(40) NOT NULL,
    imported_at DATETIME NOT NULL,
    version INTEGER NOT NULL,
    PRIMARY KEY (id)
);
CREATE TABLE polar_points (
    id INTEGER NOT NULL,
    polar_set_id INTEGER NOT NULL,
    twa_deg FLOAT NOT NULL,
    tws_knots FLOAT NOT NULL,
    speed_knots FLOAT NOT NULL,
    PRIMARY KEY (id)
);
CREATE TABLE boat_profiles (
    id INTEGER NOT NULL,
    name VARCHAR(120) NOT NULL,
    type VARCHAR(40) NOT NULL,
    loa_m FLOAT,
    beam_m FLOAT,
    draft_m FLOAT,
    version INTEGER NOT NULL,
    created_at DATETIME NOT NULL,
    PRIMARY KEY (id)
);
"""


def _old_store(path: str) -> Engine:
    """Two boats of one hull: one carries the hull's table, one its own numbers."""
    engine = create_engine(path)
    with engine.begin() as connection:
        for statement in OLD_POLAR_TABLES.split(";"):
            if statement.strip():
                connection.execute(text(statement))
        connection.execute(
            text(
                "INSERT INTO boat_types (id, name, loa_m, beam_m, draft_m, source, created_at) "
                "VALUES (1, 'Express 37', 11.28, 3.35, 1.83, 'express37.csv', '2026-12-01 10:00')"
            )
        )
        connection.execute(
            text(
                "INSERT INTO boat_type_points (id, boat_type_id, twa_deg, tws_knots, speed_knots) "
                "VALUES (1, 1, 40, 10, 5.3), (2, 1, 90, 10, 6.6)"
            )
        )
        connection.execute(
            text(
                "INSERT INTO boat_profiles (id, name, type, loa_m, beam_m, draft_m, version, "
                "created_at) VALUES "
                "(1, 'Margaret II', 'Express 37', 11.28, 3.35, 1.83, 1, '2026-12-01 10:00'), "
                "(2, 'Sockeye', 'Express 37', 11.28, 3.35, 1.83, 1, '2026-12-01 10:00')"
            )
        )
        connection.execute(
            text(
                "INSERT INTO polar_sets (id, boat_profile_id, name, source, confidence, "
                "imported_at, version) VALUES "
                "(10, 1, 'Copy of the hull table', 'express37.csv', 'generic', "
                "'2026-12-02 10:00', 1), "
                "(11, 2, 'Sockeye measured', 'sockeye.csv', 'measured', "
                "'2026-12-02 10:00', 3)"
            )
        )
        connection.execute(
            text(
                "INSERT INTO polar_points (id, polar_set_id, twa_deg, tws_knots, speed_knots) "
                "VALUES (1, 10, 40, 10, 5.3), (2, 10, 90, 10, 6.6), "
                "(3, 11, 40, 10, 4.4), (4, 11, 90, 10, 5.9)"
            )
        )
    return engine


def test_the_migration_gives_every_table_a_hull(tmp_path: Path) -> None:
    """SCRUM-973: the copy joins the hull, the boat with its own numbers becomes a hull."""
    engine = _old_store(f"sqlite:///{tmp_path / 'polars.db'}")

    assert move_polars_to_hulls(engine) == ["polar_sets.boat_type_id"]
    assert move_polars_to_hulls(engine) == []
    assert add_boat_tuning_and_type_link(engine)
    assert add_boat_tuning_and_type_link(engine) == []

    with Session(engine) as session:
        hull = stored_type(session, "Express 37")
        assert hull is not None
        # The copy is dropped: the hull holds one table, the one it was made from.
        assert [row.name for row in hull.polar_sets] == ["Express 37 polar"]
        assert [(point.twa_deg, point.speed_knots) for point in hull.polar_sets[0].points] == [
            (40.0, 5.3),
            (90.0, 6.6),
        ]
        own = stored_type(session, "Express 37 (Sockeye)")
        assert own is not None
        assert [row.name for row in own.polar_sets] == ["Sockeye measured"]
        assert own.polar_sets[0].confidence == "measured"
        assert own.polar_sets[0].version == 3
        # The differing boat keeps its numbers and names its own hull.
        sockeye = session.get(BoatProfile, 2)
        assert sockeye is not None and sockeye.type == "Express 37 (Sockeye)"
        margaret = session.get(BoatProfile, 1)
        assert margaret is not None and margaret.type == "Express 37"


def test_a_boat_with_no_stored_hull_gets_one_named_for_its_type(tmp_path: Path) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'no-hull.db'}")
    with engine.begin() as connection:
        for statement in OLD_POLAR_TABLES.split(";"):
            if statement.strip():
                connection.execute(text(statement))
        connection.execute(
            text(
                "INSERT INTO boat_profiles (id, name, type, loa_m, beam_m, draft_m, version, "
                "created_at) VALUES (1, 'Early', 'J/105', 10.5, 3.4, 1.9, 1, '2026-12-01 10:00')"
            )
        )
        connection.execute(
            text(
                "INSERT INTO polar_sets (id, boat_profile_id, name, source, confidence, "
                "imported_at, version) VALUES "
                "(5, 1, 'Early table', 'early.csv', 'measured', '2026-12-02 10:00', 1)"
            )
        )
        connection.execute(
            text(
                "INSERT INTO polar_points (id, polar_set_id, twa_deg, tws_knots, speed_knots) "
                "VALUES (1, 5, 90, 10, 6.1)"
            )
        )

    assert move_polars_to_hulls(engine) == ["polar_sets.boat_type_id"]
    add_boat_tuning_and_type_link(engine)

    with Session(engine) as session:
        hull = stored_type(session, "J/105")
        assert hull is not None
        assert [row.name for row in hull.polar_sets] == ["Early table"]
        early = session.get(BoatProfile, 1)
        assert early is not None and early.type == "J/105"
        # The boat links to the hull its type names, the one the migration made (SCRUM-1206).
        assert early.boat_type_id == hull.id


def test_a_fresh_store_and_a_stale_row_are_left_alone(tmp_path: Path) -> None:
    """A current table has nothing to move, and a set whose boat is gone is not read."""
    fresh = create_engine(f"sqlite:///{tmp_path / 'fresh.db'}")
    Base.metadata.create_all(fresh)
    assert move_polars_to_hulls(fresh) == []
    assert move_polars_to_hulls(create_engine(f"sqlite:///{tmp_path / 'none.db'}")) == []

    engine = _old_store(f"sqlite:///{tmp_path / 'stale.db'}")
    with engine.begin() as connection:
        # A boat that keeps its own numbers, whose own hull a crew already stored.
        connection.execute(
            text(
                "INSERT INTO boat_types (id, name, loa_m, beam_m, draft_m, source, created_at) "
                "VALUES (2, 'Express 37 (Sockeye)', 11.28, 3.35, 1.83, 'sockeye.csv', "
                "'2026-12-01 10:00')"
            )
        )
        connection.execute(
            text(
                "INSERT INTO boat_type_points (id, boat_type_id, twa_deg, tws_knots, speed_knots) "
                "VALUES (3, 2, 40, 10, 4.4), (4, 2, 90, 10, 5.9)"
            )
        )
        # A table whose boat was deleted: nothing reads it, so it is dropped, not moved.
        connection.execute(
            text(
                "INSERT INTO polar_sets (id, boat_profile_id, name, source, confidence, "
                "imported_at, version) VALUES "
                "(12, 99, 'Orphan', 'gone.csv', 'measured', '2026-12-02 10:00', 1)"
            )
        )

    assert move_polars_to_hulls(engine) == ["polar_sets.boat_type_id"]
    add_boat_tuning_and_type_link(engine)

    with Session(engine) as session:
        own = stored_type(session, "Express 37 (Sockeye)")
        assert own is not None
        assert [row.name for row in own.polar_sets] == ["Express 37 (Sockeye) polar"]
        sockeye = session.get(BoatProfile, 2)
        assert sockeye is not None and sockeye.type == "Express 37 (Sockeye)"
        assert sockeye.boat_type_id == own.id
