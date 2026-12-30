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
- A mark's `role` (SCRUM-1420) is added to a database made before it, with `round` for the marks
  already there.
- A course's `kind` column (SCRUM-1454) is removed from a database made before it; existing
  `official` and `verified` rows become normal courses.

A migration tool arrives with the change that needs more than that; this file is the one place a
startup conversion lives until it does.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import Connection, Engine, inspect, text

from app.class_tables import ESTIMATED_SOURCE

BoatRow = tuple[int, str, str, float | None, float | None, float | None, int | None]
HullRow = tuple[int, float | None, float | None, float | None]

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

# The tuning columns and the boat-type link this build adds (SCRUM-1206). Each statement is safe
# on every boot: the column is only added when it is absent.
TUNING_COLUMNS: tuple[tuple[str, str], ...] = (
    (
        "adjustment_factor",
        "ALTER TABLE boat_profiles ADD COLUMN adjustment_factor FLOAT NOT NULL DEFAULT 1.0",
    ),
    (
        "change_margin",
        "ALTER TABLE boat_profiles ADD COLUMN change_margin FLOAT NOT NULL DEFAULT 0.02",
    ),
    (
        "sail_change_penalty_seconds",
        "ALTER TABLE boat_profiles ADD COLUMN sail_change_penalty_seconds INTEGER NOT NULL "
        "DEFAULT 90",
    ),
    (
        "tack_gybe_penalty_seconds",
        "ALTER TABLE boat_profiles ADD COLUMN tack_gybe_penalty_seconds INTEGER NOT NULL "
        "DEFAULT 15",
    ),
    ("boat_type_id", "ALTER TABLE boat_profiles ADD COLUMN boat_type_id INTEGER"),
)

# The source sentence a boat type created by the SCRUM-1206 migration carries: it has no table yet.
MIGRATED_TYPE_SOURCE = (
    "migrated from a boat's type name and dimensions (SCRUM-1206); no polar table"
)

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


def add_mark_role(engine: Engine) -> list[str]:
    """Add the mark's `role` column to a store made before it (SCRUM-1420); return what it added."""
    added: list[str] = []
    tables = set(inspect(engine).get_table_names())
    if "marks" not in tables:
        return added
    present = {column["name"] for column in inspect(engine).get_columns("marks")}
    if "role" not in present:
        with engine.begin() as connection:
            connection.execute(
                text("ALTER TABLE marks ADD COLUMN role VARCHAR(20) NOT NULL DEFAULT 'round'")
            )
        added.append("marks.role")
    return added


def remove_course_kind(engine: Engine) -> list[str]:
    """Drop the obsolete course `kind` column from a store made before SCRUM-1454.

    The column was NOT NULL, so every old row carries `official` or `verified`; dropping it turns
    all of them into normal user courses. Safe on every boot and on a fresh store, which has no
    such column.
    """
    inspector = inspect(engine)
    if "courses" not in set(inspector.get_table_names()):
        return []
    present = {column["name"] for column in inspector.get_columns("courses")}
    if "kind" not in present:
        return []
    with engine.begin() as connection:
        connection.execute(text("ALTER TABLE courses DROP COLUMN kind"))
    return ["courses.kind"]


def add_boat_tuning_and_type_link(engine: Engine) -> list[str]:
    """Add the tuning columns and the boat-type link, and backfill existing boats (SCRUM-1206).

    Every existing boat gets 1.00, 0.02, 90 s and 15 s from the column defaults. `boat_type_id` is
    filled from the folded type name: a missing type is created from the boat's dimensions with a
    source note and no polar table, and a boat whose dimensions differ from its matched type
    becomes its own type. Safe on every boot and on a fresh store; an already linked boat is left
    as it is.
    """
    added: list[str] = []
    tables = set(inspect(engine).get_table_names())
    if TABLE not in tables:
        return added
    present = {column["name"] for column in inspect(engine).get_columns(TABLE)}
    with engine.begin() as connection:
        for name, statement in TUNING_COLUMNS:
            if name not in present:
                connection.execute(text(statement))
                added.append(f"{TABLE}.{name}")
        if "boat_types" in tables:
            added.extend(_link_boats(connection, present))
    return added


def _link_boats(connection: Connection, present: set[str]) -> list[str]:
    """Backfill `boat_type_id` for boats that carry no link yet; return the rows linked."""
    has_dims = {"loa_m", "beam_m", "draft_m"} <= present
    columns = (
        "id, name, type, loa_m, beam_m, draft_m, boat_type_id"
        if has_dims
        else "id, name, type, NULL, NULL, NULL, boat_type_id"
    )
    boats: list[BoatRow] = [
        (
            int(row[0]),
            str(row[1]),
            str(row[2]),
            None if row[3] is None else _number(row[3]),
            None if row[4] is None else _number(row[4]),
            None if row[5] is None else _number(row[5]),
            None if row[6] is None else _whole(row[6]),
        )
        for row in connection.execute(text(f"SELECT {columns} FROM boat_profiles ORDER BY id"))
    ]
    if not boats:
        return []
    hulls: dict[str, HullRow] = {}
    for row in connection.execute(
        text("SELECT id, name, loa_m, beam_m, draft_m FROM boat_types ORDER BY id")
    ):
        hulls.setdefault(
            _folded(str(row[1])),
            (
                _whole(row[0]),
                None if row[2] is None else _number(row[2]),
                None if row[3] is None else _number(row[3]),
                None if row[4] is None else _number(row[4]),
            ),
        )
    changed: list[str] = []
    next_id = max((hull[0] for hull in hulls.values()), default=0) + 1

    def make_hull(name: str, boat: BoatRow) -> int:
        nonlocal next_id
        hull_id = next_id
        next_id += 1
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
                "source": MIGRATED_TYPE_SOURCE,
                "created": _now(),
            },
        )
        hulls[_folded(name)] = (hull_id, boat[3], boat[4], boat[5])
        return hull_id

    for boat in boats:
        if boat[6] is not None:
            continue  # already linked: a second boot changes nothing
        boat_id, boat_name, type_name = boat[0], boat[1], boat[2]
        key = _folded(type_name)
        found = hulls.get(key)
        if found is None:
            hull_id = make_hull(type_name, boat)
        elif _dims_differ(found, boat):
            own = f"{type_name} ({boat_name})"
            found_own = hulls.get(_folded(own))
            hull_id = make_hull(own, boat) if found_own is None else found_own[0]
        else:
            hull_id = found[0]
        connection.execute(
            text("UPDATE boat_profiles SET boat_type_id = :hull WHERE id = :id"),
            {"hull": hull_id, "id": boat_id},
        )
        changed.append(f"boat_profiles.boat_type_id[{boat_id}]")
    return changed


def _dims_differ(hull: HullRow, boat: BoatRow) -> bool:
    """True when the boat carries a measurement its type does not: it becomes its own type."""
    for index in (1, 2, 3):
        carried = boat[index + 2]
        if carried is not None and hull[index] != carried:
            return True
    return False
