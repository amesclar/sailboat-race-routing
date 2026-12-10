"""The generic boat a store starts with (SCRUM-947, narrowed by SCRUM-943).

A fresh planner had an empty boat list and one button, so the first screen offered no boat to plan
with. One generic J/120 ships as data: polar data enters by upload, so the two class baselines that
used to seed the Olson 25 and the San Juan 24 are gone with `class_polars.py`, and no other hull is
invented. A hull the store already holds is left alone, and no boat a crew saved is touched.
"""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import BoatProfile, PolarPoint, PolarSet
from app.polars import GENERIC_CONFIDENCE, GENERIC_J120_SOURCE, generic_j120

# The name every seeded boat carries, so the list reads `Olson 25 - Generic`.
GENERIC_NAME = "Generic"

# The one table a store starts with: the generic J/120 polar, labelled generic.
J120_SEED_NAME = "J/120 generic"


@dataclass(frozen=True)
class GenericBoat:
    """One hull the store starts with: its name and the dimensions the form seeds."""

    type: str
    loa_m: float
    beam_m: float
    draft_m: float


GENERIC_BOATS: tuple[GenericBoat, ...] = (GenericBoat("J/120", 12.09, 3.65, 2.13),)


def _seed_table() -> tuple[str, str, str, list[tuple[float, float, float]]]:
    """The one table a boat can start from: the generic J/120 seed, labelled an estimate."""
    return J120_SEED_NAME, GENERIC_J120_SOURCE, GENERIC_CONFIDENCE, generic_j120()


def seed_generic_boats(session: Session) -> list[str]:
    """Add a generic boat for each hull that has none; return the hulls added, in table order."""
    folded = " ".join(GENERIC_NAME.split()).casefold()
    present = {
        " ".join(boat.type.split()).casefold()
        for boat in session.scalars(select(BoatProfile))
        if " ".join(boat.name.split()).casefold() == folded
    }
    added: list[str] = []
    for hull in GENERIC_BOATS:
        if " ".join(hull.type.split()).casefold() in present:
            continue
        boat = BoatProfile.create(
            GENERIC_NAME,
            boat_type=hull.type,
            loa_m=hull.loa_m,
            beam_m=hull.beam_m,
            draft_m=hull.draft_m,
        )
        name, source, confidence, cells = _seed_table()
        boat.polar_sets.append(
            PolarSet(
                name=name,
                source=source,
                confidence=confidence,
                points=[
                    PolarPoint(twa_deg=twa, tws_knots=tws, speed_knots=speed)
                    for twa, tws, speed in cells
                ],
            )
        )
        session.add(boat)
        added.append(hull.type)
    session.flush()
    return added
