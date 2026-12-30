"""The engine and the transaction boundary the API opens."""

from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy import create_engine, inspect, select, text

from app import db
from app.models import Base, BoatProfile
from app.upgrade import remove_course_kind


def test_database_url_defaults_to_the_local_data_file(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    assert db.database_url() == "sqlite:///./data/app.db"


def test_database_url_follows_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "sqlite:///./somewhere/else.db")
    assert db.database_url() == "sqlite:///./somewhere/else.db"


def test_a_memory_database_keeps_one_connection_for_every_session() -> None:
    engine = db.build_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    factory = db.build_session_factory(engine)
    with db.session_scope(factory) as session:
        session.add(BoatProfile.create("Margaret II"))
    with db.session_scope(factory) as session:
        assert session.scalars(select(BoatProfile)).one().name == "Margaret II"


def test_a_file_database_creates_the_folder_it_points_into(tmp_path: Path) -> None:
    """A fresh checkout has no `data` folder, and SQLite creates the file, not the folder."""
    path = tmp_path / "missing" / "deeper" / "app.db"
    engine = db.build_engine(f"sqlite:///{path}")
    Base.metadata.create_all(engine)
    assert path.exists()


def test_a_file_database_is_created_where_the_url_points(tmp_path: Path) -> None:
    path = tmp_path / "app.db"
    engine = db.build_engine(f"sqlite:///{path}")
    Base.metadata.create_all(engine)
    factory = db.build_session_factory(engine)
    with db.session_scope(factory) as session:
        session.add(BoatProfile.create("Margaret II"))
    assert path.exists()


def test_a_failed_block_is_rolled_back_and_leaves_nothing_behind() -> None:
    engine = db.build_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    factory = db.build_session_factory(engine)
    with pytest.raises(RuntimeError, match="boom"), db.session_scope(factory) as session:
        session.add(BoatProfile.create("Half written"))
        raise RuntimeError("boom")
    with db.session_scope(factory) as session:
        assert session.scalars(select(BoatProfile)).all() == []


def test_a_committed_value_is_still_readable_without_a_refresh() -> None:
    engine = db.build_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    factory = db.build_session_factory(engine)
    with db.session_scope(factory) as session:
        profile = BoatProfile.create("Margaret II")
        session.add(profile)
    with db.session_scope(factory) as session:
        assert session.scalars(select(BoatProfile)).one().name == "Margaret II"


def test_remove_course_kind_migrates_an_old_courses_table() -> None:
    """SCRUM-1454: an old store with courses.kind NOT NULL keeps its rows without the column."""
    engine = create_engine("sqlite://")
    with engine.begin() as connection:
        connection.execute(
            text(
                "CREATE TABLE courses (id INTEGER PRIMARY KEY, leg_id INTEGER NOT NULL, "
                "kind VARCHAR(20) NOT NULL, source_quote VARCHAR(480), version INTEGER NOT NULL)"
            )
        )
        connection.execute(
            text(
                "INSERT INTO courses (id, leg_id, kind, source_quote, version) "
                "VALUES (1, 5, 'official', 'SI', 1), (2, 5, 'verified', NULL, 2)"
            )
        )

    assert remove_course_kind(engine) == ["courses.kind"]
    assert remove_course_kind(engine) == []
    columns = {column["name"] for column in inspect(engine).get_columns("courses")}
    assert "kind" not in columns
    with engine.connect() as connection:
        rows = list(connection.execute(text("SELECT id, leg_id, version FROM courses ORDER BY id")))
    assert [tuple(row) for row in rows] == [(1, 5, 1), (2, 5, 2)]
    assert remove_course_kind(create_engine("sqlite://")) == []
