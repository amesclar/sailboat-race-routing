"""Copy the planner's SQLite database to one dated file per night.

    python scripts/backup.py --database data/app.db --target backups

One file per UTC date (`app-2026-12-06.db`), never overwritten on the same night, and the byte
count is printed so a cron log holds the size. The copy goes through SQLite's own backup API
rather than `cp`, which can capture a torn page while a plan is being written.

`docs/backup.md` is the other half: the restore is stop, replace the file on the volume,
start, then read `/health` and one run back.
"""

from __future__ import annotations

import argparse
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

DEFAULT_DATABASE = "data/app.db"
DEFAULT_TARGET = "backups"


def backup(database: Path, target: Path, now: datetime | None = None) -> Path:
    """Write tonight's copy and return its path, refusing to overwrite an existing night."""
    if not database.is_file():
        raise FileNotFoundError(f"{database} is not a file; point it at the SQLite database")
    moment = (now or datetime.now(UTC)).astimezone(UTC)
    destination = target / f"app-{moment:%Y-%m-%d}.db"
    if destination.exists():
        raise FileExistsError(
            f"{destination} exists; a night's copy is kept once and never overwritten"
        )
    target.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(database) as source, sqlite3.connect(destination) as copy:
        source.backup(copy)
    print(f"wrote {destination} ({destination.stat().st_size} bytes)")
    return destination


def main() -> None:
    """Read the paths from the command line and write tonight's copy."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, default=Path(DEFAULT_DATABASE))
    parser.add_argument("--target", type=Path, default=Path(DEFAULT_TARGET))
    arguments = parser.parse_args()
    backup(arguments.database, arguments.target)


if __name__ == "__main__":
    main()
