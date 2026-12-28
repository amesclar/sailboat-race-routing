"""Tacks and gybes along a routed leg (SCRUM-1124).

A tack is a turn that crosses the wind's axis through the bow; a gybe is a turn that crosses dead
downwind. The rule is the one the router's penalty uses (SCRUM-1207): a turn that stays on one side
of the wind is not a manoeuvre.

Each point of a routed leg carries the heading steered and the true wind angle it was sailed at,
both unsigned. Between two points whose reading is known, the size of the heading turn says which
of the three cases it is: a turn on one side of the wind changes TWA by the turn; a turn through
the bow changes the sum of the two TWAs by the turn; a turn through dead downwind changes the
complement of that sum by the turn. The closest of the three is taken, so a small wind shift
between two points does not invent a turn. A pair with no heading or TWA (a plan saved before this
change) carries no mark.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Literal, Protocol

ManoeuvreKind = Literal["tack", "gybe"]


@dataclass(frozen=True)
class Manoeuvre:
    """One tack or gybe on a routed leg: what it is and the point of the track it happens at.

    The point is the one the turn arrives at, where the new heading begins.
    """

    kind: ManoeuvreKind
    latitude: float
    longitude: float
    arrived_at: datetime


class PointReading(Protocol):
    """What the finder reads: a point of the track, its place, its time and its reading."""

    @property
    def latitude(self) -> float: ...

    @property
    def longitude(self) -> float: ...

    @property
    def arrived_at(self) -> datetime: ...

    @property
    def heading_deg(self) -> float | None: ...

    @property
    def twa_deg(self) -> float | None: ...


def _turn_deg(before: float, after: float) -> float:
    """The signed heading change, wrapped to -180..180."""
    return ((after - before + 180.0) % 360.0) - 180.0


def turn_kind(
    before_heading_deg: float,
    before_twa_deg: float,
    after_heading_deg: float,
    after_twa_deg: float,
) -> ManoeuvreKind | None:
    """The manoeuvre one turn makes: a tack, a gybe, or None (SCRUM-1207).

    This is the rule both the router penalty and `find_manoeuvres` use, so a charged turn and a
    marked turn cannot disagree.
    """
    turn = abs(_turn_deg(before_heading_deg, after_heading_deg))
    if turn < 1e-9:
        return None
    first = abs(before_twa_deg)
    second = abs(after_twa_deg)
    # Same side first: a tie with a crossing is not made a manoeuvre by rounding.
    best = abs(turn - abs(first - second))
    best_kind: ManoeuvreKind | None = None
    options: tuple[tuple[float, ManoeuvreKind | None], ...] = (
        (first + second, "tack"),
        (360.0 - first - second, "gybe"),
    )
    for crossing, kind in options:
        gap = abs(turn - crossing)
        if gap < best - 1e-9:
            best = gap
            best_kind = kind
    return best_kind


def _kind(before: PointReading, after: PointReading) -> ManoeuvreKind | None:
    """The manoeuvre between two points: a tack, a gybe, or None."""
    if (
        before.heading_deg is None
        or after.heading_deg is None
        or before.twa_deg is None
        or after.twa_deg is None
    ):
        return None
    return turn_kind(before.heading_deg, before.twa_deg, after.heading_deg, after.twa_deg)


def find_manoeuvres(points: Sequence[PointReading]) -> list[Manoeuvre]:
    """Every tack and gybe along one leg's points, in order."""
    found: list[Manoeuvre] = []
    for before, after in zip(points, points[1:], strict=False):
        kind = _kind(before, after)
        if kind is None:
            continue
        found.append(
            Manoeuvre(
                kind=kind,
                latitude=after.latitude,
                longitude=after.longitude,
                arrived_at=after.arrived_at,
            )
        )
    return found
