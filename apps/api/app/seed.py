"""The generic boat a store starts with (SCRUM-947, narrowed by SCRUM-943, SCRUM-960).

A fresh planner had an empty boat list and one button, so the first screen offered no boat to plan
with. One generic J/120 ships as data, with its dimensions and **no polar table**: polar data enters
this planner only by upload, so the crew brings the boat's own table and the panel says so until
they do. A hull the store already holds is left alone, and no boat a crew saved is touched.
"""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import BoatProfile

# The name every seeded boat carries, so the list reads `J/120 - Generic`.
GENERIC_NAME = "Generic"


@dataclass(frozen=True)
class GenericBoat:
    """One hull the store starts with: its name and the dimensions the form seeds."""

    type: str
    loa_m: float
    beam_m: float
    draft_m: float


GENERIC_BOATS: tuple[GenericBoat, ...] = (GenericBoat("J/120", 12.09, 3.65, 2.13),)


def seed_generic_boats(session: Session) -> list[str]:
    """Add a generic boat for each hull that has none; return the hulls added, in table order.

    No polar set is added: the boat arrives as the form would save it, and the panel's sentence
    points the crew at the upload.
    """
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
        session.add(boat)
        added.append(hull.type)
    session.flush()
    return added
