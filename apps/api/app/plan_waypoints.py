"""The waypoints of a plan, and where a user-moved waypoint sits in the course (SCRUM-1418).

A course mark is a constraint; a waypoint is a point the track passes: the start behind the start
line, every tack and gybe, every sail change and every waypoint the user moved. This module holds
the waypoint model, the point behind the start line, and the order a hard waypoint is solved in.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

from app.constraint_geometry import _distance_to_segment

# How far behind the first mark the start waypoint sits, in nautical miles: about 90 m, a boat
# length or two behind the line so the start waypoint is not the mark itself.
START_BEHIND_NM = 0.05

Mark = tuple[str, float, float]


@dataclass(frozen=True)
class Waypoint:
    """One waypoint of a plan (SCRUM-1420): id, position, kind, order and whether a user moved it.

    The kinds are `start`, `tack`, `gybe`, `sail_change` and `user`; a course mark is a constraint
    and not a waypoint.
    """

    id: str
    latitude: float
    longitude: float
    kind: str
    order: int
    user_moved: bool = False


@dataclass(frozen=True)
class HardWaypoint:
    """A waypoint a plan must pass through, in the order the request gives it (SCRUM-1420)."""

    id: str
    latitude: float
    longitude: float


def behind_start(marks: Sequence[Mark]) -> tuple[float, float]:
    """The start waypoint: `START_BEHIND_NM` behind the first mark, away from the second.

    The direction is the first leg's direction, reversed, so the waypoint sits on the pre-start
    side of the line rather than on the course.
    """
    north = marks[1][1] - marks[0][1]
    east = (marks[1][2] - marks[0][2]) * math.cos(math.radians(marks[0][1]))
    length = math.hypot(east, north)
    scale = -START_BEHIND_NM / length if length else 0.0
    latitude = marks[0][1] + north * scale / 60.0
    longitude = marks[0][2] + east * scale / (60.0 * math.cos(math.radians(marks[0][1])))
    return latitude, longitude


def assign_hard_waypoints(
    marks: Sequence[Mark], hard_waypoints: Sequence[HardWaypoint]
) -> tuple[tuple[HardWaypoint, ...], ...]:
    """The hard waypoints of each leg, in the order the request gives them.

    A hard waypoint belongs to the leg whose chord it lies nearest, so the plan passes through it in
    the stretch of the course where the user put it.
    """
    legs = len(marks) - 1
    buckets: list[list[tuple[int, HardWaypoint]]] = [[] for _ in range(legs)]
    for position, waypoint in enumerate(hard_waypoints):
        point = (waypoint.latitude, waypoint.longitude)
        nearest = min(
            range(legs),
            key=lambda index: _distance_to_segment(
                point,
                (marks[index][1], marks[index][2]),
                (marks[index + 1][1], marks[index + 1][2]),
            ),
        )
        buckets[nearest].append((position, waypoint))
    return tuple(tuple(waypoint for _, waypoint in sorted(bucket)) for bucket in buckets)


def expand_marks(marks: Sequence[Mark], hard_waypoints: Sequence[HardWaypoint]) -> tuple[Mark, ...]:
    """The marks with each leg's hard waypoints inserted before its end mark."""
    assigned = assign_hard_waypoints(marks, hard_waypoints)
    stops: list[Mark] = [marks[0]]
    for index, waypoints in enumerate(assigned):
        stops.extend((waypoint.id, waypoint.latitude, waypoint.longitude) for waypoint in waypoints)
        stops.append(marks[index + 1])
    return tuple(stops)


def build_waypoints(
    marks: Sequence[Mark],
    events: Sequence[tuple[datetime, str, str | None, float, float, bool]],
) -> tuple[Waypoint, ...]:
    """The plan's waypoints in order: the start behind the line, then the events by their moment.

    Each event is `(moment, kind, given_id, latitude, longitude, user_moved)`. A user waypoint
    keeps the id the request gave it; every other waypoint gets `WPnn` in order, with the start
    first, and skips any id a user waypoint already holds (SCRUM-1430, SCRUM-1462). A course mark
    is never a waypoint and uses `Mnn`, so a mark id and a waypoint id can never be equal.
    """
    start_latitude, start_longitude = behind_start(marks)
    ordered = sorted(events, key=lambda event: event[0])
    reserved = {event[2] for event in ordered if event[2] is not None}
    waypoints: list[Waypoint] = []
    number = 1
    for position, event in enumerate([None, *ordered]):
        if event is None:
            kind, given, latitude, longitude = "start", None, start_latitude, start_longitude
            user_moved = False
        else:
            _, kind, given, latitude, longitude, user_moved = event
        if given is not None:
            waypoint_id = given
        else:
            while f"WP{number:02d}" in reserved:
                number += 1
            waypoint_id = f"WP{number:02d}"
            number += 1
        waypoints.append(
            Waypoint(
                id=waypoint_id,
                latitude=latitude,
                longitude=longitude,
                kind=kind,
                order=position,
                user_moved=user_moved,
            )
        )
    return tuple(waypoints)
