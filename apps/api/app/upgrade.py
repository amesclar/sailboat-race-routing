"""Columns a database created before this build may be missing.

`Base.metadata.create_all` makes the tables that are absent; it never alters one that already
exists. The store lives on a volume, so a deployment or a developer's stack carries a database from
the build before this one, and a new column would make every query fail on it.

This is the first change to alter a shipped table (SCRUM-676). It adds the boat's `type` to such a
database, with the class hull as the value for the rows already there, and does nothing when the
column is present. A migration tool arrives with the change that needs more than that; this file is
the one place a startup conversion lives until it does.
"""

from sqlalchemy import Engine, inspect, text

# The column as SQLite writes it: the type, then the default every existing row takes.
BOAT_TYPE_COLUMN = "ALTER TABLE boat_profiles ADD COLUMN type VARCHAR(40) NOT NULL DEFAULT 'J/120'"

TABLE = "boat_profiles"
COLUMN = "type"


def add_missing_columns(engine: Engine) -> list[str]:
    """Bring a database made before the boat's `type` up to date; return the columns added."""
    added: list[str] = []
    tables = set(inspect(engine).get_table_names())
    if TABLE not in tables:
        # A fresh database: `create_all` has just made the table with the column in place.
        return added
    present = {column["name"] for column in inspect(engine).get_columns(TABLE)}
    if COLUMN not in present:
        with engine.begin() as connection:
            connection.execute(text(BOAT_TYPE_COLUMN))
        added.append(f"{TABLE}.{COLUMN}")
    return added
