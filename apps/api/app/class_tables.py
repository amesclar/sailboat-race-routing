"""The class tables a fresh store ships with, one per hull (SCRUM-972).

A crew that races a class with no published certificate should not have to hunt for a file before
the planner will draw a route. These three tables are the owner's own, modelled from the published
hull, rig and handicap figures — not measurements, not ORC or ORR certificates, and not copied from
anyone's database. Each carries the sentence that says so, and the table it seeds is stored with the
confidence that sentence implies.

Nothing here reaches the network: no key, no API and no licence sits between a crew and a plan. The
honest limit is that the two small classes are estimates, and the panel says so.
"""

from __future__ import annotations

from dataclasses import dataclass

# The two axes the J/120 table is drawn on: the source's angular rows, minus its beat and run VMG
# rows, which are velocities made good rather than boatspeed at an angle.
SEED_TWA: tuple[float, ...] = (52.0, 60.0, 75.0, 90.0, 110.0, 120.0, 135.0, 150.0)
SEED_TWS: tuple[float, ...] = (4.0, 6.0, 8.0, 10.0, 12.0, 14.0, 16.0, 20.0)

J120_SOURCE = (
    "WindRegatta J/120 class polar (https://windregatta.com/en/modelo/j-boats-j-120), "
    "imported 2026-12-05; 24 kt column excluded as outside the validated range"
)

# The two smaller classes have no certificate to import, so their rows were drawn from the published
# class dimensions, sail plan and PHRF range. The sentence travels with every number read from them.
ESTIMATED_SOURCE = (
    "Synthesised baseline for the {hull}, from published class dimensions, sail plan and PHRF "
    "range (owner, 2026-12-10). Not a measurement and not an ORC or ORR certificate: an estimate "
    "for planning, kept as data with no external service behind it."
)

# The angle rows and wind-speed columns the two estimated tables use: the class sheets' own axes.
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


@dataclass(frozen=True)
class ClassTable:
    """One hull: its measurements, its table, and the words that bound what the numbers are."""

    hull: str
    loa_m: float
    beam_m: float
    draft_m: float
    table: str
    source: str
    confidence: str
    twa: tuple[float, ...]
    tws: tuple[float, ...]
    speeds: tuple[tuple[float, ...], ...]

    def points(self) -> list[tuple[float, float, float]]:
        """The table as the polar store holds it: one `(angle, wind speed, speed)` per cell."""
        return [
            (angle, self.tws[column], speed)
            for row, angle in enumerate(self.twa)
            for column, speed in enumerate(self.speeds[row])
        ]


J120 = ClassTable(
    hull="J/120",
    loa_m=12.09,
    beam_m=3.65,
    draft_m=2.13,
    table="J/120 class table",
    source=J120_SOURCE,
    confidence="generic",
    twa=SEED_TWA,
    tws=SEED_TWS,
    # Boatspeed in knots by TWA and TWS, transcribed from the source table. The source's 24 kt
    # column is left out on purpose: every value in it jumps by roughly two knots over the 20 kt
    # column, which is not something a 40-foot displacement boat does.
    speeds=(
        (4.16, 5.76, 6.83, 7.43, 7.70, 7.82, 7.89, 7.99),
        (4.49, 6.07, 7.08, 7.61, 7.87, 8.01, 8.09, 8.22),
        (4.74, 6.28, 7.22, 7.74, 8.04, 8.25, 8.41, 8.61),
        (4.59, 6.21, 7.24, 7.80, 8.12, 8.39, 8.62, 9.00),
        (4.41, 6.20, 7.42, 8.03, 8.43, 8.74, 9.03, 9.62),
        (4.27, 6.09, 7.34, 8.01, 8.50, 8.93, 9.33, 10.09),
        (3.79, 5.41, 6.81, 7.70, 8.24, 8.77, 9.29, 10.75),
        (3.13, 4.55, 5.76, 6.86, 7.67, 8.12, 8.55, 9.52),
    ),
)

SAN_JUAN_24 = ClassTable(
    hull="San Juan 24",
    loa_m=7.32,
    beam_m=2.13,
    draft_m=1.22,
    table="San Juan 24 class table",
    source=ESTIMATED_SOURCE.format(hull="San Juan 24"),
    confidence="estimated",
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

OLSON_25 = ClassTable(
    hull="Olson 25",
    loa_m=7.62,
    beam_m=2.51,
    draft_m=1.37,
    table="Olson 25 class table",
    source=ESTIMATED_SOURCE.format(hull="Olson 25"),
    confidence="estimated",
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

# The tables this build ships, in the order a fresh store offers them: the class boat first.
CLASS_TABLES: tuple[ClassTable, ...] = (J120, SAN_JUAN_24, OLSON_25)


def class_table_of(hull: str | None) -> ClassTable | None:
    """The table for a hull, or none: `Olson  25` and `olson 25` are the same boat."""
    key = " ".join((hull or "").split()).casefold()
    return next((table for table in CLASS_TABLES if table.hull.casefold() == key), None)
