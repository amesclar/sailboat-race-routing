"""The isochrone router: expand a frontier in time, with the current added at every step.

SCRUM-642, the first of the three pieces the epic's tenth increment (SCRUM-601) was split
into. The fixed-track evaluator (SCRUM-629) answers what a known track costs; this answers
the other question — *where* the track should go — by expanding a frontier in time instead
of following the shortest line between the marks.

Four decisions carry the module, and each is the honest answer rather than the easy one:

  - **The frontier advances in time, not in distance.** One step is a fixed number of
    seconds, and every position in a step is reached at the same moment. That is what lets
    a building or backing forecast change the step's direction mid-leg: the conditions are
    read where and when the boat is, not once at the gun.
  - **Boat speed is through the water; the ground vector is the sum.** The polar gives a
    speed at a true wind angle, the boat carries it along its heading, and the current at
    that place and hour is added as a vector. The heading is the course through the water,
    so the boat is pushed off that line by the set — unlike the evaluator, which resolves
    the current along a track it was handed.
  - **A position is kept in a cell, and the cell keeps the position nearest the finish.**
    This is a discretisation, not a pruning rule: without it the frontier would grow by
    the heading count on every step and no leg would finish on a small VM. Dropping
    dominated positions with a speed advantage, and holding the documented runtime budget,
    is SCRUM-643.
  - **Nothing is guessed.** A finish the frontier cannot reach in the documented number of
    steps is refused by name, a frontier that cannot move is refused by name, and a step
    the polar only knows at its edge is flagged rather than priced as a prediction.

The expansion is deterministic: no wall clock, no randomness and no iteration over an
unordered set, so the same inputs give the same route, and the route a run pinned stays
the route it was planned from.

A `Uniform` field is the same wind and current everywhere: it is what a typed vector is, and it
is how a run records the route it planned when no series was fetched.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Protocol

from app.evaluate import Conditions, distance_nm
from app.polars import PolarTable

# The step the frontier advances in, in seconds. Five minutes is 0.6 nm at seven knots,
# which is fine enough for a leg between marks and coarse enough that a 20 NM leg is a few
# hundred steps rather than a few thousand on the free VM.
STEP_SECONDS = 300.0

# The headings one step tries, in degrees true. 15° is the compromise the 20 NM budget
# forces: a finer fan is a staircase the crew would not sail, a coarser one misses the
# band a favourable current sits in.
HEADING_STEP_DEG = 15.0
HEADINGS_DEG: tuple[float, ...] = tuple(
    HEADING_STEP_DEG * index for index in range(round(360.0 / HEADING_STEP_DEG))
)

# Positions are kept in cells this wide, which is about 0.6 nm of latitude. A cell keeps
# the position nearest the finish: that is how a frontier stops doubling on every step,
# and it is replaced by a real dominance test in SCRUM-643.
CELL_DEG = 0.01

# A position this close to the finish has reached it. A quarter of a mile is inside the
# mark's own passing distance and far inside the cells the frontier is kept in.
GOAL_RADIUS_NM = 0.25

# The steps one leg may take before the expansion gives up: a hundred hours, which is far
# beyond any leg of a day race and turns a course the boat cannot sail into a refusal
# instead of a hang.
MAX_STEPS = 1200

# A step that would move a position less than about a metre is not progress: the boat is
# not making way and the current is not carrying it, so the heading is skipped.
MIN_STEP_NM = 0.0005

# Mean earth radius in nautical miles, the same sphere the evaluator measures on.
EARTH_RADIUS_NM = 3440.065

LatLon = tuple[float, float]
Cell = tuple[int, int]


class RouteError(ValueError):
    """A route that cannot be computed honestly: the message is what the user is shown."""


class Field(Protocol):
    """The wind and current at a place and a moment, from the SCRUM-603 adapter."""

    def at(self, latitude: float, longitude: float, moment: datetime) -> Conditions:
        """The wind and current where the boat is, when it is there."""


@dataclass(frozen=True)
class Uniform:
    """One wind and one current everywhere: the vector a crew typed, at every step.

    A route needs a field, and a typed vector is the same conditions at every place and every
    hour, so a run can record the route it planned from one reading. It is not a forecast and
    carries no provenance: a caller with a fetched series passes the series instead.
    """

    conditions: Conditions

    def at(self, latitude: float, longitude: float, moment: datetime) -> Conditions:
        """The same wind and current wherever the boat is and whenever it is there."""
        return self.conditions


@dataclass(frozen=True)
class Position:
    """One place the route passes, and when the boat is there."""

    latitude: float
    longitude: float
    arrived_at: datetime


@dataclass(frozen=True)
class Route:
    """The chosen path, its totals, and every reason a reader should not trust a number."""

    positions: tuple[Position, ...]
    distance_nm: float
    duration_seconds: float
    arrived_at: datetime
    warnings: tuple[str, ...]


@dataclass(frozen=True)
class _Node:
    """One position in the frontier, with the position it was reached from."""

    latitude: float
    longitude: float
    arrived_at: datetime
    parent: int | None


def _cell(latitude: float, longitude: float) -> Cell:
    """The cell a position is kept in, so two near-identical positions are one."""
    return math.floor(latitude / CELL_DEG), math.floor(longitude / CELL_DEG)


def _vector(direction_deg: float, speed_knots: float) -> tuple[float, float]:
    """A course and speed as east and north components, the way a vector is added."""
    radians = math.radians(direction_deg)
    return speed_knots * math.sin(radians), speed_knots * math.cos(radians)


def _move(latitude: float, longitude: float, bearing_deg: float, distance: float) -> LatLon:
    """The point `distance` nautical miles from a point along a bearing, on the sphere."""
    angular = distance / EARTH_RADIUS_NM
    start_latitude = math.radians(latitude)
    start_longitude = math.radians(longitude)
    bearing = math.radians(bearing_deg)
    end_latitude = math.asin(
        math.sin(start_latitude) * math.cos(angular)
        + math.cos(start_latitude) * math.sin(angular) * math.cos(bearing)
    )
    end_longitude = start_longitude + math.atan2(
        math.sin(bearing) * math.sin(angular) * math.cos(start_latitude),
        math.cos(angular) - math.sin(start_latitude) * math.sin(end_latitude),
    )
    return math.degrees(end_latitude), ((math.degrees(end_longitude) + 540.0) % 360.0) - 180.0


def _checked(name: str, point: LatLon) -> None:
    """Refuse a point that is not a finite place on earth, naming which end it is."""
    latitude, longitude = point
    for label, value in (("latitude", latitude), ("longitude", longitude)):
        if not math.isfinite(value):
            raise RouteError(f"the {name}'s {label} {value!r} is not a finite number")
    if not -90 <= latitude <= 90:
        raise RouteError(f"the {name}'s latitude {latitude:g} is outside -90–90°")
    if not -180 <= longitude <= 180:
        raise RouteError(f"the {name}'s longitude {longitude:g} is outside -180–180°")


def expand(
    start: LatLon,
    finish: LatLon,
    polar: PolarTable,
    field: Field,
    *,
    starts_at: datetime,
    step_seconds: float = STEP_SECONDS,
    max_steps: int = MAX_STEPS,
) -> Route:
    """Expand a frontier from `start` and return the route the frontier reached `finish` on.

    Every refusal here is a route that cannot be computed as asked — a position that is not
    on earth, a window without a timezone, a start and a finish that are the same mark, a
    step that makes no progress, or a finish the frontier never reaches — because a route
    with a hole in it is worse than a sentence naming what is wrong.
    """
    for name, point in (("start", start), ("finish", finish)):
        _checked(name, point)
    if starts_at.tzinfo is None or starts_at.utcoffset() is None:
        raise RouteError("starts_at must carry a timezone; times are compared in UTC")
    if not math.isfinite(step_seconds) or step_seconds <= 0:
        raise RouteError(f"the step {step_seconds!r} must be a positive number of seconds")
    if max_steps < 1:
        raise RouteError(f"the step limit {max_steps} must be at least one step")
    separation = distance_nm(start, finish)
    if separation < MIN_STEP_NM:
        raise RouteError(
            "the start and the finish are the same mark, so there is no leg to route; "
            "the same mark entered twice is a course mistake, not a leg"
        )

    nodes: list[_Node] = [
        _Node(latitude=start[0], longitude=start[1], arrived_at=starts_at, parent=None)
    ]
    frontier: dict[Cell, int] = {_cell(start[0], start[1]): 0}
    warnings: list[str] = []
    clamped = False
    finish_node: int | None = None
    steps = 0

    while finish_node is None and steps < max_steps:
        steps += 1
        following: dict[Cell, tuple[int, float]] = {}
        for cell in sorted(frontier):
            node = nodes[frontier[cell]]
            arrived = node.arrived_at + timedelta(seconds=step_seconds)
            conditions = field.at(node.latitude, node.longitude, node.arrived_at)
            for heading in HEADINGS_DEG:
                twa = abs(((heading - conditions.wind_from_deg + 180.0) % 360.0) - 180.0)
                boat_speed, outside = polar.speed(twa, conditions.wind_knots)
                if outside:
                    clamped = True
                boat_east, boat_north = _vector(heading, boat_speed)
                current_east, current_north = _vector(
                    conditions.current_set_deg, conditions.current_drift_knots
                )
                east = boat_east + current_east
                north = boat_north + current_north
                ground_speed = math.hypot(east, north)
                if ground_speed <= 0:
                    # No way through the water and no current: this heading goes nowhere.
                    continue
                advance = ground_speed * step_seconds / 3600.0
                if advance < MIN_STEP_NM:
                    continue
                track = math.degrees(math.atan2(east, north)) % 360.0
                latitude, longitude = _move(node.latitude, node.longitude, track, advance)
                remaining = distance_nm((latitude, longitude), finish)
                if remaining <= GOAL_RADIUS_NM:
                    nodes.append(
                        _Node(
                            latitude=latitude,
                            longitude=longitude,
                            arrived_at=arrived,
                            parent=frontier[cell],
                        )
                    )
                    finish_node = len(nodes) - 1
                    break
                kept = following.get(_cell(latitude, longitude))
                if kept is not None and remaining >= kept[1]:
                    continue
                nodes.append(
                    _Node(
                        latitude=latitude,
                        longitude=longitude,
                        arrived_at=arrived,
                        parent=frontier[cell],
                    )
                )
                following[_cell(latitude, longitude)] = (len(nodes) - 1, remaining)
            if finish_node is not None:
                break
        if finish_node is None:
            if not following:
                raise RouteError(
                    f"the frontier could not move from step {steps}: every heading makes no "
                    f"way and the current does not carry it, so no route can be sailed"
                )
            frontier = {cell: index for cell, (index, _) in following.items()}

    if finish_node is None:
        raise RouteError(
            f"the frontier did not reach the finish within {max_steps} steps of "
            f"{step_seconds:g} s ({max_steps * step_seconds / 3600.0:.1f} h); the leg is "
            "refused rather than approximated, because the boat cannot make it good on this "
            "polar and current"
        )

    chain: list[_Node] = []
    cursor: int | None = finish_node
    while cursor is not None:
        chain.append(nodes[cursor])
        cursor = nodes[cursor].parent
    chain.reverse()
    positions = tuple(
        Position(latitude=node.latitude, longitude=node.longitude, arrived_at=node.arrived_at)
        for node in chain
    )
    distance = sum(
        distance_nm(
            (before.latitude, before.longitude),
            (after.latitude, after.longitude),
        )
        for before, after in zip(positions, positions[1:], strict=False)
    )
    if clamped:
        warnings.append(
            "the polar's edge was used at least once: a step nearer the wind than the table "
            "reaches carries the nearest speed it has, not a prediction"
        )
    warnings.append(
        f"the route is a frontier expansion in {step_seconds:g} s steps on a "
        f"{CELL_DEG:g}° cell, with the current added at every step; it is a plan, not a "
        "track, and the crew still owns the watch"
    )
    return Route(
        positions=positions,
        distance_nm=round(distance, 4),
        duration_seconds=round((positions[-1].arrived_at - starts_at).total_seconds(), 3),
        arrived_at=positions[-1].arrived_at,
        warnings=tuple(warnings),
    )
