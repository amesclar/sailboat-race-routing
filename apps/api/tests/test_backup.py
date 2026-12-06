"""The nightly copy: one file per UTC date, never overwritten, and readable back."""

import sqlite3
from datetime import UTC, datetime
from pathlib import Path

import pytest

from scripts.backup import backup

MOMENT = datetime(2026, 12, 5, 23, 15, tzinfo=UTC)


def _database(path: Path) -> Path:
    """A small database with one table and one row, shaped like the planner's own."""
    with sqlite3.connect(path) as connection:
        connection.execute("CREATE TABLE runs (id INTEGER PRIMARY KEY, name TEXT)")
        connection.execute("INSERT INTO runs (name) VALUES ('Day one')")
    return path


def test_one_copy_per_night_with_its_rows_readable(tmp_path: Path) -> None:
    database = _database(tmp_path / "app.db")

    written = backup(database, tmp_path / "backups", now=MOMENT)

    assert written.name == "app-2026-12-05.db"
    assert written.stat().st_size > 0
    with sqlite3.connect(written) as copy:
        assert copy.execute("SELECT name FROM runs").fetchone() == ("Day one",)


def test_a_second_copy_in_the_same_night_is_refused(tmp_path: Path) -> None:
    """A night is kept once: two cron runs would otherwise leave the later, smaller file."""
    database = _database(tmp_path / "app.db")
    backup(database, tmp_path / "backups", now=MOMENT)

    with pytest.raises(FileExistsError, match="never overwritten"):
        backup(database, tmp_path / "backups", now=MOMENT)


def test_a_database_that_is_not_there_is_refused_by_path(tmp_path: Path) -> None:
    """A nightly job that writes an empty file over nothing is worse than a failed cron."""
    with pytest.raises(FileNotFoundError, match="is not a file"):
        backup(tmp_path / "gone.db", tmp_path / "backups")
