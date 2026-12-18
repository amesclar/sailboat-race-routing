"""Columns and rows a database made before this build may be missing.

`Base.metadata.create_all` makes the tables that are absent; it never alters one that already
exists. The store lives on a volume, so a deployment or a developer's stack carries a database from
the build before this one, and a new column would make every query fail on it.

Three conversions live here, each one safe to run on every boot:

- A boat's `type` (SCRUM-676) is added to a database made before it, with the class hull as the
  value for the rows already there.
- A polar table moves from the boat to its hull (SCRUM-973). A stored boat whose table equals its
  hull's joins the hull; a boat whose table differs becomes its own hull, named
  `<Type> (boat name)`, and keeps its numbers. A table the hull already holds is dropped,
  never duplicated.
- The seeded class-table source sentence loses its old ORC/PHRF wording (SCRUM-1213); stored boat
  types and polar tables carrying the exact old sentence are rewritten. Saved plan snapshots keep
  their frozen copy.

A migration tool arrives with the change that needs more than that; this file is the one place a
startup conversion lives until it does.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import Connection, Engine, inspect, text

from app.class_tables import ESTIMATED_SOURCE

# The seeded class-table source sentence before SCRUM-1213 named PHRF, ORC and ORR.
OLD_ESTIMATED_SOURCE = (
    "Synthesised baseline for the {hull}, from published class dimensions, sail plan and PHRF "
    "range (owner, 2026-12-10). Not a measurement and not an ORC or ORR certificate: an estimate "
    "for planning, kept as data with no external service behind it."
)

# The column as SQLite writes it: the type, then the default every existing row takes.
BOAT_TYPE_COLUMN = "ALTER TABLE boat_profiles ADD COLUMN type VARCHAR(40) NOT NULL DEFAULT 'J/120'"

TABLE = "boat_profiles"
COLUMN = "type"

# The table as it is after this build: the hull owns the row, and the boat's column is gone.
POLAR_SET_TABLE = """
CREATE TABLE polar_sets_new (
    id INTEGER NOT NULL PRIMARY KEY,
    boat_type_id INTEGER NOT NULL,
    name VARCHAR(120) NOT NULL,
    source VARCHAR(240) NOT NULL,
    confidence VARCHAR(40) NOT NULL,
    imported_at DATETIME NOT NULL,
    version INTEGER NOT NULL
)
"""

Cell = tuple[float, float, float]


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


def move_polars_to_hulls(engine: Engine) -> list[str]:
    """Give every stored table a hull to belong to (SCRUM-973); return what moved."""
    inspector = inspect(engine)
    if "polar_sets" not in set(inspector.get_table_names()):
        return []
    present = {column["name"] for column in inspector.get_columns("polar_sets")}
    if "boat_type_id" in present:
        return []
    with engine.begin() as connection:
        _move(connection)
    return ["polar_sets.boat_type_id"]


def rewrite_estimated_sources(engine: Engine) -> list[str]:
    """Replace the old class-table source sentence with neutral words (SCRUM-1213)."""
    tables = set(inspect(engine).get_table_names())
    if "boat_types" not in tables or "polar_sets" not in tables:
        return []
    statements = {
        "boat_types.source": "UPDATE boat_types SET source = :new WHERE source = :old",
        "polar_sets.source": "UPDATE polar_sets SET source = :new WHERE source = :old",
    }
    changed: list[str] = []
    with engine.begin() as connection:
        for hull in ("San Juan 24", "Olson 25"):
            old = OLD_ESTIMATED_SOURCE.format(hull=hull)
            new = ESTIMATED_SOURCE.format(hull=hull)
            for key, statement in statements.items():
                result = connection.execute(text(statement), {"new": new, "old": old})
                if result.rowcount > 0 and key not in changed:
                    changed.append(key)
    return changed


def _folded(name: str | None) -> str:
    """The name a comparison uses, as `boat_types.folded` does."""
    return " ".join((name or "").split()).casefold()


def _now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S.%f")


def _whole(value: object) -> int:
    """A key read back from SQLite, which the driver may hand over as any numeric type."""
    return int(str(value))


def _number(value: object) -> float:
    """A cell read back from SQLite, which the driver may hand over as any numeric type."""
    return float(str(value))


class _Table:
    """One table on its way to a hull: the old row's labels, with the hull it now belongs to."""

    __slots__ = ("id", "hull", "name", "source", "confidence", "imported_at", "version")

    def __init__(
        self,
        id: int,  # noqa: A002 - the column's name, as the row carries it
        hull: int,
        name: str,
        source: str,
        confidence: str,
        imported_at: object,
        version: int,
    ) -> None:
        self.id = id
        self.hull = hull
        self.name = name
        self.source = source
        self.confidence = confidence
        self.imported_at = imported_at
        self.version = version


def _move(connection: Connection) -> None:
    """Read the old rows, decide each table's hull, and rewrite the table under its new shape."""
    tables = set(inspect(connection).get_table_names())
    boats: list[Any] = [
        tuple(row)
        for row in connection.execute(
            text("SELECT id, name, type, loa_m, beam_m, draft_m FROM boat_profiles ORDER BY id")
        )
    ]
    hulls: list[Any] = (
        [
            tuple(row)
            for row in connection.execute(
                text("SELECT id, name, source FROM boat_types ORDER BY id")
            )
        ]
        if "boat_types" in tables
        else []
    )
    hull_points: dict[int, list[Cell]] = {}
    if "boat_type_points" in tables:
        for type_id, twa, tws, speed in connection.execute(
            text(
                "SELECT boat_type_id, twa_deg, tws_knots, speed_knots FROM boat_type_points "
                "ORDER BY boat_type_id, twa_deg, tws_knots"
            )
        ):
            hull_points.setdefault(_whole(type_id), []).append(
                (_number(twa), _number(tws), _number(speed))
            )
    sets: list[Any] = [
        tuple(row)
        for row in connection.execute(
            text(
                "SELECT id, boat_profile_id, name, source, confidence, imported_at, version "
                "FROM polar_sets ORDER BY id"
            )
        )
    ]
    cells: dict[int, list[Cell]] = {}
    for set_id, twa, tws, speed in connection.execute(
        text(
            "SELECT polar_set_id, twa_deg, tws_knots, speed_knots FROM polar_points "
            "ORDER BY polar_set_id, twa_deg, tws_knots"
        )
    ):
        cells.setdefault(_whole(set_id), []).append((_number(twa), _number(tws), _number(speed)))

    rows, new_hulls, moves, new_points = _decide(boats, hulls, hull_points, sets, cells)

    connection.execute(text(POLAR_SET_TABLE))
    for hull_id, name, source, boat in new_hulls:
        connection.execute(
            text(
                "INSERT INTO boat_types (id, name, loa_m, beam_m, draft_m, source, created_at) "
                "VALUES (:id, :name, :loa, :beam, :draft, :source, :created)"
            ),
            {
                "id": hull_id,
                "name": name,
                "loa": boat[3],
                "beam": boat[4],
                "draft": boat[5],
                "source": source,
                "created": _now(),
            },
        )
    for name, boat_id in moves:
        connection.execute(
            text("UPDATE boat_profiles SET type = :name WHERE id = :id"),
            {"name": name, "id": boat_id},
        )
    kept: set[int] = set()
    for row in rows:
        connection.execute(
            text(
                "INSERT INTO polar_sets_new "
                "(id, boat_type_id, name, source, confidence, imported_at, version) "
                "VALUES (:id, :hull, :name, :source, :confidence, :imported, :version)"
            ),
            {
                "id": row.id,
                "hull": row.hull,
                "name": row.name,
                "source": row.source,
                "confidence": row.confidence,
                "imported": row.imported_at,
                "version": row.version,
            },
        )
        kept.add(row.id)
    for set_id, cell in new_points:
        connection.execute(
            text(
                "INSERT INTO polar_points (polar_set_id, twa_deg, tws_knots, speed_knots) "
                "VALUES (:set, :twa, :tws, :speed)"
            ),
            {"set": set_id, "twa": cell[0], "tws": cell[1], "speed": cell[2]},
        )
    for set_id in cells:
        if set_id not in kept:
            connection.execute(
                text("DELETE FROM polar_points WHERE polar_set_id = :id"), {"id": set_id}
            )
    connection.execute(text("DROP TABLE polar_sets"))
    connection.execute(text("ALTER TABLE polar_sets_new RENAME TO polar_sets"))


def _decide(
    boats: list[Any],
    hulls: list[Any],
    hull_points: dict[int, list[Cell]],
    sets: list[Any],
    cells: dict[int, list[Cell]],
) -> tuple[
    list[_Table], list[tuple[int, str, str, Any]], list[tuple[str, int]], list[tuple[int, Cell]]
]:
    """The rows the new table holds, the hulls to make first, the boats to rename, its cells."""
    next_id = max((int(row[0]) for row in sets), default=0) + 1
    next_hull = max((int(row[0]) for row in hulls), default=0) + 1
    names = {int(hull[0]): _folded(hull[1]) for hull in hulls}
    held: dict[int, list[Cell]] = {}
    rows: list[_Table] = []
    new_hulls: list[tuple[int, str, str, Any]] = []
    moves: list[tuple[str, int]] = []
    new_points: list[tuple[int, Cell]] = []

    # A hull's own points become its table, so a boat's copy of them can be dropped below.
    for hull_id, name, source in hulls:
        points = hull_points.get(int(hull_id))
        if points:
            rows.append(
                _Table(next_id, int(hull_id), f"{name} polar", source, "generic", _now(), 1)
            )
            new_points.extend((next_id, cell) for cell in points)
            held[int(hull_id)] = points
            next_id += 1

    def named(name: str) -> int | None:
        key = _folded(name)
        return next((hull_id for hull_id, folded in names.items() if folded == key), None)

    by_boat = {int(boat[0]): boat for boat in boats}
    for row in sets:
        set_id = int(row[0])
        boat = by_boat.get(int(row[1]))
        if boat is None:
            continue  # its boat is gone, so nothing reads the table
        type_name = str(boat[2])
        own = cells.get(set_id, [])
        hull_id = named(type_name)
        if hull_id is None:
            hull_id = next_hull
            next_hull += 1
            new_hulls.append((hull_id, type_name, str(row[3]), boat))
            names[hull_id] = _folded(type_name)
        elif hull_id in held and sorted(held[hull_id]) != sorted(own):
            # These numbers are the boat's own: it becomes its own hull and keeps them.
            own_name = f"{type_name} ({boat[1]})"
            named_hull = named(own_name)
            if named_hull is None:
                hull_id = next_hull
                next_hull += 1
                new_hulls.append((hull_id, own_name, str(row[3]), boat))
                names[hull_id] = _folded(own_name)
            else:
                hull_id = named_hull
            # The boat names the hull that holds its numbers, whether it was made now or before.
            moves.append((own_name, int(boat[0])))
        if hull_id in held:
            continue  # the hull already holds these numbers: the copy is dropped
        held[hull_id] = own
        rows.append(_Table(set_id, hull_id, row[2], row[3], row[4], row[5], row[6]))
    return rows, new_hulls, moves, new_points
