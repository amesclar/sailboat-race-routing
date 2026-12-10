"""Class baselines that ship as data, one table per hull (SCRUM-938, SCRUM-939).

A crew that races a class with no published certificate should not have to hunt for a file before
the planner will draw a route. These tables are the owner's own baselines, modelled from the
published hull, rig and handicap figures for the class — not measurements, not ORC or ORR
certificates, and not copied from anyone's database. Each row therefore carries the sentence that
says so, and the polar set it seeds is stored as `estimated`, never `verified`.

Nothing here reaches the network, so no key, no API and no licence sits between a crew and a plan;
the honest limit is that the numbers are an estimate and the panel says so.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class ClassTable:
    """One hull's baseline: the axes, the speeds, and the words that bound what they are."""

    name: str
    source: str
    twa: tuple[float, ...]
    tws: tuple[float, ...]
    speeds: tuple[tuple[float, ...], ...]


# The two axes every table here is drawn on: the wind angles and wind speeds the class sheets use.
# A row is one wind angle, and each column is one wind speed, so a table reads as it was written.
TWA: tuple[float, ...] = (
    40.0,
    45.0,
    52.0,
    60.0,
    75.0,
    90.0,
    110.0,
    120.0,
    135.0,
    150.0,
    165.0,
    180.0,
)
TWS: tuple[float, ...] = (6.0, 8.0, 10.0, 12.0, 14.0, 16.0, 20.0)

OLSON_25_SOURCE = (
    "Synthesised baseline for the Olson 25, from published class dimensions, sail plan and PHRF "
    "range (owner, 2026-12-10). Not a measurement and not an ORC or ORR certificate: an estimate "
    "for planning, kept as data with no external service behind it."
)

OLSON_25 = ClassTable(
    name="Olson 25 class baseline",
    source=OLSON_25_SOURCE,
    twa=TWA,
    tws=TWS,
    speeds=(
        (4.02, 5.15, 5.90, 6.12, 6.22, 6.25, 6.18),
        (4.38, 5.46, 6.12, 6.32, 6.42, 6.46, 6.40),
        (4.72, 5.74, 6.32, 6.52, 6.64, 6.70, 6.68),
        (4.95, 5.92, 6.46, 6.68, 6.82, 6.92, 6.98),
        (5.10, 6.04, 6.58, 6.84, 7.05, 7.25, 7.45),
        (5.05, 6.02, 6.60, 6.92, 7.22, 7.55, 8.05),
        (4.82, 5.88, 6.52, 6.95, 7.38, 7.85, 8.65),
        (4.55, 5.68, 6.40, 6.88, 7.42, 8.02, 9.10),
        (4.05, 5.22, 6.08, 6.62, 7.20, 7.85, 9.25),
        (3.45, 4.55, 5.52, 6.18, 6.72, 7.35, 8.75),
        (2.95, 3.92, 4.85, 5.58, 6.15, 6.70, 7.90),
        (2.75, 3.65, 4.52, 5.25, 5.85, 6.38, 7.45),
    ),
)

SAN_JUAN_24_SOURCE = (
    "Synthesised baseline for the San Juan 24, from published class dimensions, sail plan and PHRF "
    "range (owner, 2026-12-10). Not a measurement and not an ORC or ORR certificate: an estimate "
    "for planning, kept as data with no external service behind it."
)

SAN_JUAN_24 = ClassTable(
    name="San Juan 24 class baseline",
    source=SAN_JUAN_24_SOURCE,
    twa=TWA,
    tws=TWS,
    speeds=(
        (3.74, 4.76, 5.46, 5.68, 5.78, 5.80, 5.74),
        (4.08, 5.06, 5.66, 5.88, 5.96, 6.00, 5.95),
        (4.38, 5.32, 5.84, 6.04, 6.14, 6.18, 6.16),
        (4.58, 5.48, 5.96, 6.16, 6.26, 6.32, 6.34),
        (4.70, 5.58, 6.04, 6.25, 6.38, 6.48, 6.58),
        (4.65, 5.55, 6.05, 6.30, 6.46, 6.62, 6.82),
        (4.42, 5.38, 5.95, 6.28, 6.50, 6.74, 7.08),
        (4.15, 5.15, 5.78, 6.16, 6.45, 6.75, 7.18),
        (3.68, 4.70, 5.42, 5.88, 6.22, 6.58, 7.05),
        (3.12, 4.10, 4.90, 5.45, 5.85, 6.20, 6.72),
        (2.68, 3.55, 4.35, 4.95, 5.42, 5.80, 6.28),
        (2.50, 3.30, 4.05, 4.65, 5.15, 5.55, 6.02),
    ),
)

# The tables this build ships, keyed by the hull as a boat stores it, folded for matching.
CLASS_TABLES: dict[str, ClassTable] = {
    "olson 25": OLSON_25,
    "san juan 24": SAN_JUAN_24,
}


def class_table_of(boat_type: str | None) -> ClassTable | None:
    """The table for a hull, or none: `Olson  25` and `olson 25` are the same boat."""
    return CLASS_TABLES.get(" ".join((boat_type or "").split()).casefold())


def points_of(table: ClassTable) -> list[tuple[float, float, float]]:
    """A table as the polar store holds it: one `(angle, wind speed, boat speed)` per cell."""
    return [
        (angle, wind_speed, speed)
        for row, angle in enumerate(table.twa)
        for column, wind_speed in enumerate(table.tws)
        for speed in (table.speeds[row][column],)
    ]
