"""Hulls a crew adds, and the polar table each one owns (SCRUM-951, SCRUM-973).

Polar data enters this planner by upload (SCRUM-943), so a hull's table arrives with the hull: a
crew adds a name, its measurements and one uploaded table, read by the same parser an import uses.

The table belongs to the hull, not to a boat. Two boats of one hull read the same numbers, so an
edit to the hull's table shows on both, and each boat keeps its own dimensions and sails.
"""

from __future__ import annotations

from collections.abc import Iterable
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


def table_of(boat_type: BoatType) -> PolarSet | None:
    """A hull's table: one hull carries one, so the first row is the table (SCRUM-973)."""
    return boat_type.polar_sets[0] if boat_type.polar_sets else None


def cells_of(polars: PolarSet) -> list[tuple[float, float, float]]:
    """A table as the importer writes it: one cell of angle, wind speed and speed."""
    return [
        (point.twa_deg, point.tws_knots, point.speed_knots)
        for point in sorted(polars.points, key=lambda point: (point.twa_deg, point.tws_knots))
    ]


def same_cells(
    left: Iterable[tuple[float, float, float]], right: Iterable[tuple[float, float, float]]
) -> bool:
    """True when two tables hold the same numbers, whatever order they were written in."""
    return sorted(left) == sorted(right)


def table_rows(
    cells: Iterable[tuple[float, float, float]],
    name: str,
    source: str,
    confidence: str,
    *,
    now: datetime | None = None,
) -> PolarSet:
    """A hull's table from parsed cells, with the label it must always carry."""
    return PolarSet(
        name=name,
        source=source,
        confidence=confidence,
        imported_at=now or utcnow(),
        points=[
            PolarPoint(twa_deg=twa, tws_knots=tws, speed_knots=speed) for twa, tws, speed in cells
        ],
    )


def hull_for(session: Session, boat: BoatProfile) -> BoatType | None:
    """The boat type a boat links to (SCRUM-1206); the link, never a name match."""
    if boat.boat_type_id is None:
        return None
    return session.get(BoatType, boat.boat_type_id)


def draft_of(session: Session, boat: BoatProfile) -> float | None:
    """The draft this boat's type carries, or None when the type records none (SCRUM-1206)."""
    hull = hull_for(session, boat)
    return None if hull is None else hull.draft_m
