"""Hulls a crew adds, and the polar table their boats start from (SCRUM-951).

The three hulls this build holds a compiled table for are `class_polars.py`; every other hull used
to be refused. A crew can now add one: a name, its measurements and one uploaded table, read by the
same parser an import uses. A boat of that type copies the table when it is saved, so the type stays
a template — a later edit to it changes the next boat, never one already planned with.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import BoatProfile, BoatType, PolarPoint, PolarSet, utcnow


def folded(name: str | None) -> str:
    """The name a comparison uses: `Express  37` and `express 37` are one hull."""
    return " ".join((name or "").split()).casefold()


def stored_type(session: Session, name: str | None) -> BoatType | None:
    """The type a crew stored under this name, or none."""
    key = folded(name)
    if not key:
        return None
    return next(
        (
            boat_type
            for boat_type in session.scalars(select(BoatType).order_by(BoatType.id))
            if folded(boat_type.name) == key
        ),
        None,
    )


def cells_of(boat_type: BoatType) -> list[tuple[float, float, float]]:
    """A type's table as the polar store holds it: one cell of angle, wind speed and speed."""
    return [
        (point.twa_deg, point.tws_knots, point.speed_knots)
        for point in sorted(boat_type.points, key=lambda point: (point.twa_deg, point.tws_knots))
    ]


def copy_into(boat: BoatProfile, boat_type: BoatType, *, now: datetime | None = None) -> PolarSet:
    """A boat's own copy of its type's table, with the upload and the day in its source.

    A copy, not a link: the row carries the numbers, so editing the type afterwards cannot change
    what an existing boat plans from.
    """
    day = (now or utcnow()).date().isoformat()
    return PolarSet(
        name=f"{boat_type.name} default polar",
        source=(
            f"Default polar for the {boat_type.name} type, uploaded {day} from "
            f"{boat_type.source} (SCRUM-951). A copy: a later edit to the type leaves it alone."
        ),
        confidence="generic",
        points=[
            PolarPoint(twa_deg=twa, tws_knots=tws, speed_knots=speed)
            for twa, tws, speed in cells_of(boat_type)
        ],
    )
