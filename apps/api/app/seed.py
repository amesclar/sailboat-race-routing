"""The generic boats a store starts with (SCRUM-947, SCRUM-972).

A fresh planner had an empty boat list and one button, so the first screen offered no boat to plan
with. Three boats now ship as data, one per class table this build holds — `J/120 - Generic`,
`San Juan 24 - Generic` and `Olson 25 - Generic` — each with its hull's table stored as one polar
set, so a new crew can plan with any of the three at once.

The table belongs to the hull (SCRUM-973): the seed stores it once, on the hull, and the boat reads
it. A hull the store already holds is left alone, so a table a crew uploaded is never replaced, and
no boat a crew saved is touched.

A generic boat that took a crew's own table becomes its own hull (SCRUM-973), and it still counts as
the generic boat for its class: the seed adds no second one, so the list stays at three however many
tables a crew uploads (SCRUM-1012).
"""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.boat_types import stored_type
from app.class_tables import CLASS_TABLES, ClassTable, class_table_of
from app.models import BoatProfile, BoatType, PolarPoint, PolarSet

# The name every seeded boat carries, so the list reads `J/120 - Generic`.
GENERIC_NAME = "Generic"

# The three hulls, in the order the class list offers them.
GENERIC_HULLS: tuple[str, ...] = ("J/120", "San Juan 24", "Olson 25")


@dataclass(frozen=True)
class GenericBoat:
    """One hull the store starts with: its name and the dimensions the form seeds."""

    type: str
    loa_m: float
    beam_m: float
    draft_m: float


def generic_boats() -> tuple[GenericBoat, ...]:
    """The three hulls with the measurements their class tables were drawn for."""
    boats = []
    for hull in GENERIC_HULLS:
        table = class_table_of(hull)
        if table is not None:
            boats.append(GenericBoat(hull, table.loa_m, table.beam_m, table.draft_m))
    return tuple(boats)


def _class_of(boat: BoatProfile) -> str:
    """The class a boat belongs to.

    A boat whose own table differs from its hull's becomes its own hull named `<Type> (boat name)`
    (SCRUM-973), and it still belongs to the class it was seeded for. Reading the class off the
    hull's name is what keeps the seed from adding a second boat for that class (SCRUM-1012).
    """
    return boat.type.split(" (")[0]


def seed_generic_boats(session: Session) -> list[str]:
    """Add a generic boat for each hull that has none; return the hulls added, in table order."""
    folded = " ".join(GENERIC_NAME.split()).casefold()
    present = {
        " ".join(_class_of(boat).split()).casefold()
        for boat in session.scalars(select(BoatProfile))
        if " ".join(boat.name.split()).casefold() == folded
    }
    added: list[str] = []
    for table in CLASS_TABLES:
        hull_type = _seed_hull(session, table)
        hull = generic_boats()[GENERIC_HULLS.index(table.hull)]
        if " ".join(hull.type.split()).casefold() in present:
            continue
        boat = BoatProfile.create(
            GENERIC_NAME,
            boat_type_id=hull_type.id,
            type_name=hull_type.name,
        )
        session.add(boat)
        added.append(hull.type)
    session.flush()
    return added


def _seed_hull(session: Session, table: ClassTable) -> BoatType:
    """Store the class table on its hull, unless the store already holds that hull."""
    held = stored_type(session, table.hull)
    if held is not None:
        return held  # a hull the store holds keeps the table it has, uploaded or shipped
    hull = BoatType(
        name=table.hull,
        loa_m=table.loa_m,
        beam_m=table.beam_m,
        draft_m=table.draft_m,
        source=table.source,
    )
    session.add(hull)
    session.flush()
    hull.polar_sets.append(
        PolarSet(
            name=table.table,
            source=table.source,
            confidence=table.confidence,
            points=[
                PolarPoint(twa_deg=twa, tws_knots=tws, speed_knots=speed)
                for twa, tws, speed in table.points()
            ],
        )
    )
    session.flush()
    return hull
