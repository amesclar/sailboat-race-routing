"""The isochrone frontier: the fastest path found by expanding in time.

This is the first piece of what SCRUM-601 promised, split into SCRUM-642, SCRUM-643 and SCRUM-644.
It does one thing: from the start mark it holds a frontier of positions that share one instant,
sails every heading in a cone towards the finish for one step, and moves each position along the
ground vector its own boatspeed and the current at that place and hour give it. The first frontier
that reaches the finish is the route, and every point of it keeps the heading, angles and speeds
that produced it, so a reader can see why the line bends where it does.

What it deliberately does not do:

  - **No proof of dominance beyond the cell.** A cell records the arrival of the position that
    reached it, and that record is compared as a time rather than as a distance still to go: a boat
    that reaches the place later is behind there and has no better water ahead, so it is dominated
    and dropped before the next step. That keeps the frontier a wavefront rather than a filled disc,
    and it is a grid, not a proof: a position reached later through a different neighbourhood is
    dropped with it. What bounds the work is the horizon and the two caps, and each one is refused
    with its own limit named rather than by searching until it gives up.
  - **No sails.** The polar is read at its face value; a schedule with a sail per leg is SCRUM-644.
  - **Rounding sides, one mark at a time (SCRUM-759).** A confirmed mark whose rounding side the
    course states is rounded rather than crossed: the leg before it and the leg after it end at a
    point `ROUNDING_GAP_NM` off the mark, on the side that leaves the mark on the side asked for, so
    both segments pass it that way. The route says which marks steered it, and a mark with no side
    is not constrained — it is neither guessed nor silently reported as passed.
  - **No restricted areas, and land only as coarse as the grid.** A route here
    is a geometric answer, and with a land grid handed over (the endpoints hand the bundled GLOBE
    1 km one) every step is sampled against it: a candidate that enters a cell it calls land is
    dropped before it joins the frontier, so the line goes round a headland rather than across it,
    and the route says how many were dropped and where the first one was. Whether a route is
    *legal* is SCRUM-605's check, on its own route, on purpose: the two questions are different,
    and the grid sees nothing smaller than a kilometre.
  - **No schedule of its own.** One call answers "where would I sail" between two marks;
    walking a whole confirmed course mark to mark, with an arrival at each mark and a sail per leg,
    is `route_course` below (SCRUM-644), which calls this for every leg.

Determinism is a promise, not a coincidence: no wall clock is read, headings are generated in a
fixed order, and a tie is broken by that order. The same inputs give the same route, which is what
makes a saved run reproducible.

**The field is held over the course.** `HeldField` is one reading everywhere, `SeriesField` samples
the forecast in time but not in place, because no gridded wind or current product is built yet.
Both say so through `describe`, and the route carries that sentence in its warnings rather than
letting a one-point forecast look like a modelled field. `PlaceField` samples the current in place
as well (SCRUM-958): the CO-OPS prediction stations are near enough to a course to give each pass
its own water, so a step reads the station that covers it and the wind stays a series.

**`route_course` is the leg-by-leg schedule** (SCRUM-644): the confirmed marks in order, each leg
solved by `route` from the arrival of the leg before it, so the second leg is searched in the water
the first one arrives in rather than at the gun — a plan that held the gun's reading for every
leg would hide the build or the back between marks, which is what the crew plans around. Each
leg carries one sail from the crossover table, chosen for the leg's own bearing and the reading at
its start, with the change penalty between legs, and the polar is scaled by that sail's factor for
the whole leg. That factor is this module's one approximation: the sail is held along the leg
rather than re-chosen at each heading, and the leg's warnings say so.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from typing import Protocol

from app.depth_mask import DepthGrid
from app.evaluate import (
    CHANGE_MARGIN,
    Conditions,
    ConditionsAt,
    Plan,
    PlannedLeg,
    SailRule,
    TrackPoint,
    bearing_deg,
    called_for_sail,
    choose_sail,
    round_to_second,
    sail_plan,
    sail_warnings,
)
from app.exports import waypoint_labels
from app.geo import distance_nm
from app.land_mask import LandGrid
from app.polars import PolarTable

# One step is two minutes: long enough that a leg is a handful of steps rather than hundreds, short
# enough that a building current is not held constant across half a mile.
DEFAULT_STEP_SECONDS = 120.0

# Fifteen degrees of heading between candidates: five either side of the cone's centre before the
# fan reaches its edge, which is enough to find a detour around a band and cheap enough to run.
DEFAULT_HEADING_STEP_DEG = 15.0

# The cone either side of the bearing to the finish. Sailing more than 90° away from the mark is
# never faster than sailing towards it on a boat that has to make ground, so the cone is the whole
# search space and the frontier does not expand behind itself.
DEFAULT_MAX_TURN_DEG = 90.0

DEFAULT_MAX_STEPS = 600
DEFAULT_MAX_EVALUATIONS = 3_000_000

# Positions that fall in the same cell of this size are one place, and the first position to
# arrive keeps it. It is the coarse grid the route is found on, and the record is the arrival, not
# the distance still to go: a boat that reaches the place later is behind there and has no better
# water ahead, so it cannot win.
DEFAULT_CELL_NM = 0.1


def shortest_step_seconds(polar: PolarTable, cell_nm: float = DEFAULT_CELL_NM) -> float:
    """The shortest step that can leave a grid cell, in whole seconds.

    An arrival in the cell it started in is discarded as already reached, so a step shorter than
    the distance the boat covers in it cannot move the frontier at all and the search spends its
    whole horizon in one cell (SCRUM-925). The fastest cell of the polar is the one that answers,
    because a slower heading is the caller's choice and not a reason to refuse.
    """
    fastest = max(speed for row in polar.speeds for speed in row)
    if fastest <= 0:
        raise ValueError("a polar with no speed above 0 kn cannot plan a step")
    return math.ceil(cell_nm / fastest * 3600.0)


# How far off a mark the route passes when the course says which side to leave it on: 0.02 NM,
# about 37 m. The route check counts a pass inside 0.05 NM as rounding it, and a track through the
# mark itself is neither side, so the line bends just far enough that the check agrees with the
# route instead of finding it illegal (SCRUM-759).
ROUNDING_GAP_NM = 0.02

# The horizon a plan may look ahead. A leg is hours at a few knots; a search that promises a week is
# a different question at a different cost, so `step_seconds × max_steps` is refused at the input
# rather than run until a cap stops it.
MAX_HORIZON_SECONDS = 48 * 3600.0

# Below this the ground vector is no speed at all: the current is running as fast as the boat and
# the heading cannot make ground. A candidate that cannot move is refused, not priced at zero.
MIN_GROUND_SPEED_KNOTS = 0.05

# The map's own limit: the planar step below multiplies longitude by cos(latitude), and that factor
# reaches zero at the pole. No race is sailed there, so a start outside this band is refused rather
# than silently distorted.
MAX_ABSOLUTE_LATITUDE = 80.0

# How far apart a step is sampled against the land grid: about 185 m, five samples to a 1 km cell,
# the spacing `constraints.py` checks a saved route with, so a step cannot jump over a cell of land.
# A constant rather than a setting: it belongs to the grid, and a finer chart arrives with its own
# module.
LAND_SAMPLE_NM = 0.1

LatLon = tuple[float, float]


class VectorField(Protocol):
    """The wind and current at a place and a moment, and a sentence saying what was sampled."""

    def at(self, latitude: float, longitude: float, moment: datetime) -> Conditions:
        """The conditions at one position and time."""
        ...

    def describe(self) -> str:
        """What the field covers, in the words the route's warnings carry."""
        ...


@dataclass(frozen=True)
class HeldField:
    """One wind and one current vector, held over the whole course and the whole plan.

    This is the hand-entered case and the honest one for a short leg: the same numbers the fixed
    track evaluator is given, placed under every candidate heading.
    """

    conditions: Conditions

    def at(self, latitude: float, longitude: float, moment: datetime) -> Conditions:
        """The same reading everywhere: position and time are not sampled."""
        return self.conditions

    def describe(self) -> str:
        """Say plainly that nothing varies."""
        reading = self.conditions
        return (
            "conditions: one reading held over the whole course — wind "
            f"{reading.wind_from_deg:.0f}° at {reading.wind_knots:.1f} kn, current setting "
            f"{reading.current_set_deg:.0f}° at {reading.current_drift_knots:.1f} kn"
        )


@dataclass(frozen=True)
class SeriesField:
    """A fetched series sampled at each step, held over the whole course.

    The time dimension is real: the wind builds and backs as the plan walks. The place dimension is
    not — a series is one point's forecast — so the field says so instead of implying a grid.
    """

    series: ConditionsAt

    def at(self, latitude: float, longitude: float, moment: datetime) -> Conditions:
        """The series at a moment; `latitude` and `longitude` are not used."""
        return self.series.at(moment)

    def describe(self) -> str:
        """Name the half that is modelled and the half that is not."""
        return (
            "conditions: a forecast series sampled at each step and held over the whole course; "
            "the position is not sampled, because no gridded field is built yet"
        )


class CurrentReading(Protocol):
    """One current at a place and moment, as the field reads it: the set, and the drift.

    Read-only properties, because the sample that answers is a frozen dataclass: a protocol with
    writable attributes would refuse it and the field would have to copy every reading.
    """

    @property
    def set_deg(self) -> float: ...

    @property
    def drift_knots(self) -> float: ...


class CurrentPlaces(Protocol):
    """The stations near a point, answering the current there and then (SCRUM-958)."""

    def at(self, latitude: float, longitude: float, moment: datetime) -> CurrentReading | None:
        """The blended current at a place and moment, or `None` when no station reaches it."""
        ...

    def describe(self) -> str:
        """What the blend covers, in the words the route's warnings carry."""
        ...


@dataclass(frozen=True)
class PlaceField:
    """A forecast series in time, and the current sampled by place as well as by hour.

    The wind stays one point's series, because no gridded wind field is built. The current does
    not: the prediction stations cover the passes a course sails, so each step reads the water it
    is in rather than a vector blended at the start (SCRUM-958). Where no station reaches a point
    the series' own current is held there, and the route says how many points that happened at
    rather than letting a held vector look like a sampled one.
    """

    series: ConditionsAt
    places: CurrentPlaces
    missed: list[str] = field(default_factory=list)

    def at(self, latitude: float, longitude: float, moment: datetime) -> Conditions:
        """The series at a moment, with its current replaced by the blend at this place."""
        reading = self.series.at(moment)
        current = self.places.at(latitude, longitude, moment)
        if current is None:
            self.missed.append(f"{latitude:.3f}, {longitude:.3f}")
            return reading
        return replace(
            reading,
            current_set_deg=current.set_deg,
            current_drift_knots=current.drift_knots,
        )

    def describe(self) -> str:
        """Name the half that is modelled and the half that is blended by place."""
        sentence = (
            f"conditions: {self.places.describe()}; the wind is one forecast series sampled at "
            "each step and held over the whole course, because no gridded wind field is built"
        )
        if self.missed:
            sentence += (
                f"; no station was within range at {len(self.missed)} point(s), and the series' "
                "current was held there"
            )
        return sentence


@dataclass(frozen=True)
class RoutePoint:
    """One point of the route, with the reading that put it there.

    `heading_deg` is the course *steered*; the point's own position is where the ground vector
    carried the boat, which is a different line whenever the current crosses it. `outside_range` is
    the polar's own flag: the speed is the table's edge, not an interpolation.
    """

    index: int
    latitude: float
    longitude: float
    arrived_at: datetime
    heading_deg: float
    twa_deg: float
    tws_knots: float
    wind_from_deg: float
    boat_speed_knots: float
    ground_speed_knots: float
    outside_range: bool


@dataclass(frozen=True)
class Route:
    """The whole answer: every point in order, the totals, and what a reader must not trust."""

    course_kind: str
    field: str
    points: tuple[RoutePoint, ...]
    distance_nm: float
    duration_seconds: float
    arrived_at: datetime
    steps: int
    candidates: int
    refused: int
    warnings: tuple[str, ...]


@dataclass(frozen=True)
class Rounding:
    """One mark the course gives a side for, and the point the route rounds it at.

    The point is `ROUNDING_GAP_NM` from the mark, on the side that leaves the mark on the side the
    course asks for, so the leg before it and the leg after it both pass it that way. It travels
    with the answer so a saved run pins which marks steered it: a changed side is a different run
    (SCRUM-759).
    """

    name: str
    side: str
    latitude: float
    longitude: float


@dataclass(frozen=True)
class _Node:
    """One position on the frontier, holding the index of the node it came from.

    The parent is an index rather than a reference: the frontier is a list that grows, and a chain
    of frozen dataclasses comparing themselves by value would make every lookup cost the path.
    """

    latitude: float
    longitude: float
    arrived_at: datetime
    parent: int | None
    heading_deg: float
    twa_deg: float
    tws_knots: float
    wind_from_deg: float
    boat_speed_knots: float
    ground_speed_knots: float
    outside_range: bool


def route(
    start: tuple[str, float, float],
    finish: tuple[str, float, float],
    polar: PolarTable,
    field: VectorField,
    *,
    starts_at: datetime,
    step_seconds: float = DEFAULT_STEP_SECONDS,
    heading_step_deg: float = DEFAULT_HEADING_STEP_DEG,
    max_turn_deg: float = DEFAULT_MAX_TURN_DEG,
    cell_nm: float = DEFAULT_CELL_NM,
    max_steps: int = DEFAULT_MAX_STEPS,
    max_evaluations: int = DEFAULT_MAX_EVALUATIONS,
    sail_factor: float = 1.0,
    land: LandGrid | None = None,
    depth: DepthGrid | None = None,
    course_kind: str = "verified",
    conditions_note: str | None = None,
) -> Route:
    """Expand a frontier from `start` until it reaches `finish`, and return the path it came by.

    Every refusal names the limit it hit or the number that cannot be used, because a router that
    returns a route it could not sail is worse than one that stops: the crew cannot tell the two
    apart from the output.

    `sail_factor` scales the polar by the sail the leg is sailed with: `route_course` chooses one
    sail per leg and passes its factor here, so the line found is the line that sail gives.

    `land` is the grid every admitted step is sampled against: a candidate that enters a cell it
    calls land is dropped, counted, and named in the warnings with the grid and the point, so a
    detour has an explanation. The start and the finish are not sampled — a race may put a mark on
    the shoreline — and without a grid at all the route says land was not checked rather than
    implying clear water.

    `depth` is the same test for water: a candidate that enters a cell whose recorded depth is
    below the boat's draft times three is dropped and named with its depth and the draft, and a
    cell inside the grid with no recorded depth is refused rather than read as clear (SCRUM-845). A
    point outside the grid is not checked, and the route says how many samples it could not check.
    """
    if starts_at.tzinfo is None or starts_at.utcoffset() is None:
        raise ValueError("starts_at must carry a timezone; times are stored and compared in UTC")
    if not math.isfinite(step_seconds) or not 0 < step_seconds <= 3600:
        raise ValueError(f"step {step_seconds!r} must be between 0 and 3600 seconds")
    if not math.isfinite(heading_step_deg) or not 0 < heading_step_deg <= 90:
        raise ValueError(f"heading step {heading_step_deg!r} must be above 0 and at most 90°")
    if not math.isfinite(max_turn_deg) or not 0 <= max_turn_deg <= 180:
        raise ValueError(f"max turn {max_turn_deg!r} must be between 0 and 180°")
    if not math.isfinite(cell_nm) or cell_nm <= 0:
        raise ValueError(f"cell {cell_nm!r} must be a positive number of nautical miles")
    if max_steps < 1:
        raise ValueError(f"max steps {max_steps} must be at least 1")
    shortest = shortest_step_seconds(polar, cell_nm)
    if step_seconds < shortest:
        raise ValueError(
            f"a step of {step_seconds:g} s moves at most "
            f"{step_seconds * max(speed for row in polar.speeds for speed in row) / 3600:.3f} NM "
            f"at this polar's fastest speed, less than the {cell_nm:g} NM grid, so every arrival "
            f"falls in the cell before it and the frontier cannot advance; the shortest step this "
            f"grid can record is {shortest} s"
        )
    if step_seconds * max_steps > MAX_HORIZON_SECONDS:
        raise ValueError(
            f"a horizon of {max_steps} steps of {step_seconds:g} s is "
            f"{step_seconds * max_steps / 3600:g} h, beyond the "
            f"{MAX_HORIZON_SECONDS / 3600:g} h a plan may look ahead"
        )
    if max_evaluations < 1:
        raise ValueError(f"max evaluations {max_evaluations} must be at least 1")
    if not math.isfinite(sail_factor) or sail_factor <= 0:
        raise ValueError(f"sail factor {sail_factor!r} must be a positive number")

    start_lat, start_lon = start[1], start[2]
    finish_lat, finish_lon = finish[1], finish[2]
    for name, latitude, longitude in (
        (start[0], start_lat, start_lon),
        (finish[0], finish_lat, finish_lon),
    ):
        if abs(latitude) > MAX_ABSOLUTE_LATITUDE:
            raise ValueError(
                f"'{name}' is at {latitude:.1f}°; a route is not computed beyond "
                f"±{MAX_ABSOLUTE_LATITUDE:.0f}°"
            )
        if not -180 <= longitude <= 180:
            raise ValueError(f"'{name}' is at longitude {longitude}, which is outside -180–180°")
    total = distance_nm((start_lat, start_lon), (finish_lat, finish_lon))
    if total < 1e-6:
        raise ValueError(f"'{start[0]}' and '{finish[0]}' are the same position; there is no route")

    opening = bearing_deg((start_lat, start_lon), (finish_lat, finish_lon))
    opening_reading = field.at(start_lat, start_lon, starts_at)
    opening_twa = _twa(opening, opening_reading.wind_from_deg)
    opening_polar, opening_outside = polar.speed(opening_twa, opening_reading.wind_knots)
    opening_speed = opening_polar * sail_factor

    nodes: list[_Node] = [
        _Node(
            latitude=start_lat,
            longitude=start_lon,
            arrived_at=starts_at,
            parent=None,
            heading_deg=round(opening, 2),
            twa_deg=round(opening_twa, 2),
            tws_knots=round(opening_reading.wind_knots, 2),
            wind_from_deg=round(opening_reading.wind_from_deg, 2),
            boat_speed_knots=round(opening_speed, 3),
            ground_speed_knots=round(opening_speed, 3),
            outside_range=opening_outside,
        )
    ]
    frontier: list[int] = [0]
    # The start's own cell is reached at the gun: nothing there can be reached earlier.
    reached: dict[tuple[int, int], datetime] = {(0, 0): starts_at}
    candidates = 0
    dominated = 0
    refused = 0
    land_refused = 0
    land_at: LatLon | None = None
    shallow_refused = 0
    dry_refused = 0
    shallow_at: _Shallow | None = None
    dry_at: _Shallow | None = None
    depth_unchecked = 0
    outside_count = 1 if opening_outside else 0
    step = 0
    arrival: int | None = None
    finish_at: datetime | None = None

    while step < max_steps and arrival is None:
        moment = starts_at + timedelta(seconds=step * step_seconds)
        next_moment = moment + timedelta(seconds=step_seconds)
        best_at: datetime | None = None
        best: _Node | None = None
        next_frontier: list[int] = []
        for parent in frontier:
            here = nodes[parent]
            towards = bearing_deg((here.latitude, here.longitude), (finish_lat, finish_lon))
            reading = field.at(here.latitude, here.longitude, moment)
            for offset, heading in enumerate(_fan(towards, heading_step_deg, max_turn_deg)):
                candidates += 1
                if candidates > max_evaluations:
                    raise ValueError(
                        f"the frontier needed more than {max_evaluations} candidates without "
                        "reaching the finish; the candidate cap is the job budget, and a bigger "
                        "one is a different question"
                    )
                east, north = _ground_vector(heading, polar, reading, sail_factor)
                ground = math.hypot(east, north)
                if ground < MIN_GROUND_SPEED_KNOTS:
                    refused += 1
                    continue
                advance = ground * step_seconds / 3600.0
                twa = _twa(heading, reading.wind_from_deg)
                boat, outside = polar.speed(twa, reading.wind_knots)
                outside_count += int(outside)
                remaining_here = distance_nm(
                    (here.latitude, here.longitude), (finish_lat, finish_lon)
                )
                if offset == 0 and remaining_here <= advance:
                    # The mark is reachable inside this step and this heading points at it: the last
                    # leg is that straight line, so the arrival is exact and never overshoots it.
                    # The finish itself is not sampled — a mark on the shoreline sits in a cell the
                    # grid calls land, and refusing it would refuse the race's own finish — but the
                    # water between here and it is, so the last hop cannot cut a point either.
                    hit = (
                        None
                        if land is None
                        else _first_land(
                            (here.latitude, here.longitude),
                            (finish_lat, finish_lon),
                            land,
                            include_end=False,
                        )
                    )
                    if hit is not None:
                        land_refused += 1
                        land_at = land_at or hit
                        continue
                    if depth is not None:
                        shallow, unchecked = _first_shallow(
                            (here.latitude, here.longitude),
                            (finish_lat, finish_lon),
                            depth,
                            include_end=False,
                        )
                        depth_unchecked += unchecked
                        if shallow is not None:
                            if shallow.depth_m is None:
                                dry_refused += 1
                                dry_at = dry_at or shallow
                            else:
                                shallow_refused += 1
                                shallow_at = shallow_at or shallow
                            continue
                    arrived = round_to_second(
                        moment + timedelta(seconds=remaining_here / ground * 3600)
                    )
                    if best_at is None or arrived < best_at:
                        best_at, best = (
                            arrived,
                            _Node(
                                latitude=finish_lat,
                                longitude=finish_lon,
                                arrived_at=arrived,
                                parent=parent,
                                heading_deg=round(heading, 2),
                                twa_deg=round(twa, 2),
                                tws_knots=round(reading.wind_knots, 2),
                                wind_from_deg=round(reading.wind_from_deg, 2),
                                boat_speed_knots=round(boat, 3),
                                ground_speed_knots=round(ground, 3),
                                outside_range=outside,
                            ),
                        )
                    continue
                track = (math.degrees(math.atan2(east, north)) + 360.0) % 360.0
                latitude, longitude = _advance(here.latitude, here.longitude, track, advance)
                node = _Node(
                    latitude=latitude,
                    longitude=longitude,
                    arrived_at=next_moment,
                    parent=parent,
                    heading_deg=round(heading, 2),
                    twa_deg=round(twa, 2),
                    tws_knots=round(reading.wind_knots, 2),
                    wind_from_deg=round(reading.wind_from_deg, 2),
                    boat_speed_knots=round(boat, 3),
                    ground_speed_knots=round(ground, 3),
                    outside_range=outside,
                )
                key = _cell(latitude, longitude, start_lat, start_lon, cell_nm)
                record = reached.get(key)
                if record is not None and next_moment >= record:
                    # Another position reaches this cell no later, and a boat behind at the same
                    # place has no better water ahead, so it cannot win: drop it before the next
                    # step. The comparison is the arrival time, never the distance still to go.
                    dominated += 1
                    continue
                hit = (
                    None
                    if land is None
                    else _first_land((here.latitude, here.longitude), (latitude, longitude), land)
                )
                if hit is not None:
                    # The grid calls this cell land: the candidate is refused before it joins the
                    # frontier, so the detour is the route. Dropping it after the cell was recorded
                    # would let land dominate the water on either side of it.
                    land_refused += 1
                    land_at = land_at or hit
                    continue
                if depth is not None:
                    shallow, unchecked = _first_shallow(
                        (here.latitude, here.longitude), (latitude, longitude), depth
                    )
                    depth_unchecked += unchecked
                    if shallow is not None:
                        # Too shallow, or no depth recorded: refused before the cell is recorded
                        # for the same reason land is, so a shallow cannot dominate the water
                        # beside it.
                        if shallow.depth_m is None:
                            dry_refused += 1
                            dry_at = dry_at or shallow
                        else:
                            shallow_refused += 1
                            shallow_at = shallow_at or shallow
                        continue
                reached[key] = next_moment
                nodes.append(node)
                next_frontier.append(len(nodes) - 1)
        if best is not None:
            nodes.append(best)
            arrival = len(nodes) - 1
            finish_at = best_at
        frontier = next_frontier
        step += 1

    if arrival is None or finish_at is None:
        blocked = f"{refused} candidates could not make ground"
        if land is not None and land_refused:
            blocked += f", {land_refused} ran into land on the {land.source}"
        if depth is not None and (shallow_refused or dry_refused):
            blocked += (
                f", {shallow_refused + dry_refused} were in water too shallow for the "
                f"boat's draft on the {depth.source}"
            )
        raise ValueError(
            f"the frontier did not reach '{finish[0]}' in {max_steps} steps of {step_seconds:g} s "
            f"({blocked}); the horizon is {max_steps} steps, and a longer one is a different plan"
        )

    selected: list[_Node] = []
    cursor: int | None = arrival
    while cursor is not None:
        node = nodes[cursor]
        selected.append(node)
        cursor = node.parent
    selected.reverse()

    points: list[RoutePoint] = [
        RoutePoint(
            index=position,
            latitude=node.latitude,
            longitude=node.longitude,
            arrived_at=node.arrived_at,
            heading_deg=node.heading_deg,
            twa_deg=node.twa_deg,
            tws_knots=node.tws_knots,
            wind_from_deg=node.wind_from_deg,
            boat_speed_knots=node.boat_speed_knots,
            ground_speed_knots=node.ground_speed_knots,
            outside_range=node.outside_range,
        )
        for position, node in enumerate(selected, start=1)
    ]

    warnings: list[str] = []
    if course_kind != "verified":
        warnings.append(
            f"the course is {course_kind}, not verified by the crew; this route follows a track "
            "nobody has confirmed"
        )
    warnings.append(field.describe())
    warnings.append(
        f"the route is the fastest path found on a {cell_nm:g} NM grid at {heading_step_deg:g}° "
        "heading steps; a finer grid is a different, more expensive answer"
    )
    if land is None:
        warnings.append(
            "land was not checked: no land grid was given, so this route may cross a headland"
        )
    elif land_refused and land_at is not None:
        warnings.append(
            f"{land_refused} candidate headings were dropped where the {land.source} calls the "
            f"cell land — the first at {land_at[0]:.4f}, {land_at[1]:.4f} — so the line goes round "
            "that water rather than across it. The grid is about a kilometre across and sees "
            "nothing smaller than a cell"
        )
    if depth is None:
        warnings.append(
            "water depth was not checked: no depth grid was given for the boat's draft, so this "
            "route may cross a shoal"
        )
    else:
        if shallow_refused and shallow_at is not None:
            warnings.append(
                f"{shallow_refused} candidate headings were dropped where the water is shallower "
                f"than this boat needs — the first at {shallow_at.latitude:.4f}, "
                f"{shallow_at.longitude:.4f}, where the {depth.source} records "
                f"{shallow_at.depth_m:g} m and a draft of "
                f"{depth.draft_m:g} m needs {depth.required_m:g} m (draft times 3) — so the line "
                "goes round that water rather than across it"
            )
        if dry_refused and dry_at is not None:
            warnings.append(
                f"{dry_refused} candidate headings were dropped where the {depth.source} records "
                f"no depth area — the first at {dry_at.latitude:.4f}, {dry_at.longitude:.4f} — "
                "because a cell with no answer is not clear water"
            )
        if depth_unchecked:
            warnings.append(
                f"water depth was not checked at {depth_unchecked} sampled points outside the "
                f"{depth.source} grid, so a shoal there is not in this answer"
            )
    if outside_count:
        warnings.append(
            f"{outside_count} of {candidates} candidate readings sat outside the polar's grid and "
            "were priced at the table's edge rather than interpolated"
        )
    if refused:
        warnings.append(
            f"{refused} candidate headings could not be made good — the current ran as fast as the "
            "boat — and were dropped rather than given a zero speed"
        )
    if dominated:
        warnings.append(
            f"{dominated} candidate positions were dominated — another position reached their cell "
            "no later, so they were dropped before the next step rather than expanded"
        )
    if conditions_note:
        warnings.append(conditions_note)

    return Route(
        course_kind=course_kind,
        field=field.describe(),
        points=tuple(points),
        distance_nm=round(_path_nm(points), 4),
        duration_seconds=round((finish_at - starts_at).total_seconds(), 3),
        arrived_at=finish_at,
        steps=step,
        candidates=candidates,
        refused=refused,
        warnings=tuple(warnings),
    )


@dataclass(frozen=True)
class RoutedLeg:
    """One leg of a routed course: the marks it joins, the sail, and the line it was found on.

    `points` are the route's own positions, each carrying the reading that put it there, so the map
    and the files can show why the line bends where it does. `distance_nm` is the distance sailed,
    which is longer than the bearing's when the current sets the boat off its own line.
    """

    index: int
    from_waypoint: str
    to_waypoint: str
    sail: str
    started_at: datetime
    arrived_at: datetime
    distance_nm: float
    duration_seconds: float
    steps: int
    candidates: int
    refused: int
    points: tuple[RoutePoint, ...]
    warnings: tuple[str, ...]


@dataclass(frozen=True)
class RoutedCourse:
    """A confirmed course solved mark to mark: one route per leg, one sail per leg."""

    course_kind: str
    field: str
    legs: tuple[RoutedLeg, ...]
    distance_nm: float
    duration_seconds: float
    arrived_at: datetime
    steps: int
    candidates: int
    refused: int
    warnings: tuple[str, ...]
    # The marks the course gave a side for, with the point each was rounded at: the run's pins carry
    # them, so a saved answer says which instructions steered it (SCRUM-759).
    roundings: tuple[Rounding, ...]
    # The same legs as the plan a fixed track returns, with each leg's solved line in its
    # points, so the plan's GPX, CSV and PDF take a routed schedule without a second shape.
    plan: Plan


def route_course(
    marks: Sequence[tuple[str, float, float]],
    polar: PolarTable,
    field: VectorField,
    rules: Sequence[SailRule],
    *,
    starts_at: datetime,
    step_seconds: float = DEFAULT_STEP_SECONDS,
    heading_step_deg: float = DEFAULT_HEADING_STEP_DEG,
    max_turn_deg: float = DEFAULT_MAX_TURN_DEG,
    cell_nm: float = DEFAULT_CELL_NM,
    max_steps: int = DEFAULT_MAX_STEPS,
    max_evaluations: int = DEFAULT_MAX_EVALUATIONS,
    change_margin: float = CHANGE_MARGIN,
    land: LandGrid | None = None,
    depth: DepthGrid | None = None,
    rounding: Sequence[str | None] = (),
    course_kind: str = "verified",
    conditions_note: str | None = None,
    inventory: Sequence[str] | None = None,
) -> RoutedCourse:
    """Solve a confirmed course mark to mark, with an arrival at each mark and a sail per leg.

    Each leg is `route` called from the arrival of the leg before it, so the second leg is searched
    in the water the first one arrives in: a schedule that held the gun's reading for every leg
    would hide the build or the back between marks, which is what the crew plans around.

    The sail is chosen for the leg's own bearing and the reading at its start, and then held for the
    whole leg, because the polar is scaled by one factor per leg. That is the approximation this
    makes, and the leg's own warnings say so instead of hiding it.

    `land` and `depth` are handed to every leg unchanged, so one grid of each checks the whole
    course and the schedule cannot be part checked against one source and part against another.

    `rounding` is the side the course gives for each mark, in the marks' order, or `None` where it
    gives none. A mark between two others with `port` or `starboard` is not crossed: both legs that
    meet it end `ROUNDING_GAP_NM` away, on that side, so the trace passes it the way the course asks
    and the route check agrees. A mark with no side is not constrained and nothing is assumed about
    it; when some marks are constrained and others are not, the route says which it could not check.
    The first and last marks are not rounded — a route begins and ends on them — and a side stated
    for either is reported rather than sailed (SCRUM-759).
    """
    if len(marks) < 2:
        raise ValueError("a course needs at least two marks to have a leg")
    if not rules:
        raise ValueError("the crossover table is empty; a leg cannot be given a sail")
    if not math.isfinite(change_margin) or not 0 <= change_margin < 1:
        raise ValueError(f"change margin {change_margin} must be at least 0 and below 1")
    sides = tuple(rounding)
    if sides and len(sides) != len(marks):
        raise ValueError(
            f"rounding has {len(sides)} entries for {len(marks)} marks; a side belongs to one mark"
        )
    sides = sides or (None,) * len(marks)
    # The points the legs are solved between: each mark, or the point it is rounded at.
    points, roundings = _rounding_points(marks, sides)

    labels = waypoint_labels([name for name, _, _ in marks])
    legs: list[RoutedLeg] = []
    planned: list[PlannedLeg] = []
    # The sails' notices also go on the plan, because the GPX and the CSV read the plan's list
    # rather than each leg's (SCRUM-976).
    notices: list[str] = []
    in_force: SailRule | None = None
    cursor = starts_at
    for index, (previous, following) in enumerate(zip(marks, marks[1:], strict=False), start=1):
        from_name, from_lat, from_lon = previous
        to_name, to_lat, to_lon = following
        reading = field.at(from_lat, from_lon, cursor)
        bearing = bearing_deg((from_lat, from_lon), (to_lat, to_lon))
        twa = _twa(bearing, reading.wind_from_deg)
        in_force = choose_sail(
            rules, twa, reading.wind_knots, in_force, change_margin, index, inventory=inventory
        )
        start_speed, outside = polar.speed(twa, reading.wind_knots)
        # The horizon follows the leg rather than a fixed count of steps: a 12 NM beat in a
        # light breeze is hours, and a plan refused because its horizon was shorter than the
        # leg is a refusal a crew cannot act on. Three times the leg at the sail's own speed,
        # floored by whatever the caller asked for, is what is searched.
        reach = distance_nm((from_lat, from_lon), (to_lat, to_lon))
        expected_seconds = reach / max(start_speed * in_force.factor, 1.0) * 3600.0
        # The default is a horizon and an explicit count is a limit: a caller that passed its
        # own number meant it, and a caller that left the default asked for enough steps to sail
        # the leg it handed over.
        derived = max(DEFAULT_MAX_STEPS, int(3.0 * expected_seconds / step_seconds) + 60)
        horizon = derived if max_steps == DEFAULT_MAX_STEPS else max_steps
        result = route(
            points[index - 1],
            points[index],
            polar,
            field,
            starts_at=cursor,
            step_seconds=step_seconds,
            heading_step_deg=heading_step_deg,
            max_turn_deg=max_turn_deg,
            cell_nm=cell_nm,
            max_steps=horizon,
            max_evaluations=max_evaluations,
            sail_factor=in_force.factor,
            land=land,
            depth=depth,
        )
        # A sail the boat lacks, or one past its design range, reaches the leg, the schedule, the
        # CSV, the GPX and both PDF tables through these two lists (SCRUM-976).
        sail_notes = sail_warnings(
            index,
            from_name,
            to_name,
            in_force,
            called_for_sail(rules, twa, reading.wind_knots),
            reading.wind_knots,
            inventory,
        )
        notices.extend(sail_notes)
        leg_warnings = (
            *result.warnings,
            *sail_notes,
            f"leg {index} ({from_name} -> {to_name}): the plan '{sail_plan(in_force.sail)}' was "
            f"chosen for the leg's course at {twa:.0f}° TWA in "
            f"{reading.wind_knots:.1f} kn and held for the whole leg, so its factor is "
            "the leg's rather than each heading's",
        )
        legs.append(
            RoutedLeg(
                index=index,
                from_waypoint=labels[index - 1],
                to_waypoint=labels[index],
                sail=sail_plan(in_force.sail),
                started_at=cursor,
                arrived_at=result.arrived_at,
                distance_nm=result.distance_nm,
                duration_seconds=result.duration_seconds,
                steps=result.steps,
                candidates=result.candidates,
                refused=result.refused,
                points=result.points,
                warnings=leg_warnings,
            )
        )
        polar_speeds: list[float] = []
        for before, after in zip(result.points, result.points[1:], strict=False):
            there = field.at(after.latitude, after.longitude, after.arrived_at)
            course_made_good = bearing_deg(
                (before.latitude, before.longitude), (after.latitude, after.longitude)
            )
            angle = _twa(course_made_good, there.wind_from_deg)
            polar_speeds.append(polar.speed(angle, there.wind_knots)[0] * in_force.factor)
        planned.append(
            PlannedLeg(
                index=index,
                from_waypoint=labels[index - 1],
                to_waypoint=labels[index],
                from_mark=from_name,
                to_mark=to_name,
                bearing_deg=bearing,
                distance_nm=result.distance_nm,
                twa_deg=twa,
                tws_knots=reading.wind_knots,
                wind_from_deg=reading.wind_from_deg,
                current_set_deg=reading.current_set_deg,
                current_drift_knots=reading.current_drift_knots,
                boat_speed_knots=(sum(polar_speeds) / len(polar_speeds) if polar_speeds else 0.0),
                ground_speed_knots=result.distance_nm / (result.duration_seconds / 3600.0),
                sail=sail_plan(in_force.sail),
                outside_range=outside,
                started_at=cursor,
                arrived_at=result.arrived_at,
                warnings=(
                    *leg_warnings,
                    "the boat speed is the mean of the polar speeds along this leg's points "
                    "and the ground speed is the distance sailed over the time it took, "
                    "because a routed leg bends",
                ),
                points=tuple(
                    TrackPoint(
                        latitude=point.latitude,
                        longitude=point.longitude,
                        arrived_at=point.arrived_at,
                    )
                    for point in result.points
                ),
            )
        )
        cursor = result.arrived_at

    warnings: list[str] = []
    if course_kind != "verified":
        warnings.append(
            f"the course is {course_kind}, not verified by the crew; this route follows a track "
            "nobody has confirmed"
        )
    warnings.append(field.describe())
    warnings.append(
        f"the route is solved leg by leg between {len(marks)} marks, each leg on a {cell_nm:g} NM "
        f"grid at {heading_step_deg:g}° heading steps; a finer grid is a different, more "
        "expensive answer"
    )
    warnings.extend(_rounding_warnings(marks, sides, roundings))
    warnings.extend(notices)
    if conditions_note:
        warnings.append(conditions_note)

    plan = Plan(
        course_kind=course_kind,
        legs=tuple(planned),
        distance_nm=round(sum(leg.distance_nm for leg in planned), 4),
        duration_seconds=round((cursor - starts_at).total_seconds(), 3),
        arrived_at=cursor,
        warnings=tuple(warnings),
    )
    return RoutedCourse(
        course_kind=course_kind,
        field=field.describe(),
        legs=tuple(legs),
        distance_nm=plan.distance_nm,
        duration_seconds=plan.duration_seconds,
        arrived_at=cursor,
        steps=sum(leg.steps for leg in legs),
        candidates=sum(leg.candidates for leg in legs),
        refused=sum(leg.refused for leg in legs),
        warnings=tuple(warnings),
        roundings=roundings,
        plan=plan,
    )


def route_plan(
    marks: Sequence[tuple[str, float, float]],
    polar: PolarTable,
    field: VectorField,
    rules: Sequence[SailRule],
    *,
    starts_at: datetime,
    step_seconds: float = DEFAULT_STEP_SECONDS,
    change_margin: float = CHANGE_MARGIN,
    land: LandGrid | None = None,
    depth: DepthGrid | None = None,
    rounding: Sequence[str | None] = (),
    course_kind: str = "verified",
    conditions_note: str | None = None,
    inventory: Sequence[str] | None = None,
) -> Plan:
    """The routed schedule in the shape the evaluator gives, so one plan serves every reader.

    The screen, the GPX and the CSV all take a `Plan`; this is the same plan `route_course`
    solves, with each leg's solved line in its points, so the exports and the page cannot
    describe different courses (SCRUM-665).
    """
    return route_course(
        marks,
        polar,
        field,
        rules,
        starts_at=starts_at,
        step_seconds=step_seconds,
        change_margin=change_margin,
        land=land,
        depth=depth,
        rounding=rounding,
        course_kind=course_kind,
        conditions_note=conditions_note,
        inventory=inventory,
    ).plan


def _first_land(
    start: LatLon, end: LatLon, land: LandGrid, *, include_end: bool = True
) -> LatLon | None:
    """The first point of a step the grid calls land, or `None` when the step stays in water.

    Sampled at `LAND_SAMPLE_NM`, the spacing the route check uses, so a step cannot jump a cell
    between two samples even at twenty knots. The start is never sampled: it was admitted by the
    step before it, or it is the start mark, which a race may place on the shoreline.

    `include_end=False` is the last straight line to the finish, whose own cell is allowed to be
    land for the same reason.
    """
    steps = max(1, math.ceil(distance_nm(start, end) / LAND_SAMPLE_NM))
    last = steps if include_end else steps - 1
    for index in range(1, last + 1):
        latitude = start[0] + (end[0] - start[0]) * index / steps
        longitude = start[1] + (end[1] - start[1]) * index / steps
        if land.is_land(latitude, longitude):
            return latitude, longitude
    return None


def _rounding_points(
    marks: Sequence[tuple[str, float, float]], sides: Sequence[str | None]
) -> tuple[tuple[tuple[str, float, float], ...], tuple[Rounding, ...]]:
    """The point each leg is solved between, and the marks whose side moved it.

    A mark the course gives a side for is passed on that side rather than through: the point is
    `ROUNDING_GAP_NM` off the mark, square to the direction the boat travels as it goes by — the
    bisector of the two legs that meet there — so both segments pass it the same way and the route
    check's own cross product agrees. The first and last marks stay where they are: a route begins
    and ends on them, and a side stated for either is reported rather than sailed.
    """
    points = list(marks)
    roundings: list[Rounding] = []
    for index in range(1, len(marks) - 1):
        side = sides[index]
        if side not in ("port", "starboard"):
            continue
        name = marks[index][0]
        gate = _gate(marks[index - 1], marks[index], marks[index + 1], side)
        points[index] = (name, gate[0], gate[1])
        roundings.append(Rounding(name=name, side=side, latitude=gate[0], longitude=gate[1]))
    return tuple(points), tuple(roundings)


def _gate(
    before: tuple[str, float, float],
    mark: tuple[str, float, float],
    after: tuple[str, float, float],
    side: str,
) -> LatLon:
    """The point a mark is rounded at: `ROUNDING_GAP_NM` off it, on the side the boat passes it.

    The direction the boat travels as it goes by is the bisector of the two legs that meet at the
    mark; the point is placed square to it. For `port` the mark is left on the boat's left, so the
    point sits to its right, and `starboard` is the other way. A course that runs dead straight
    through the mark has no bisector, so the leg it arrives on is the direction.
    """
    east, north = _direction(before, mark)
    out_east, out_north = _direction(mark, after)
    course_east, course_north = east + out_east, north + out_north
    length = math.hypot(course_east, course_north)
    if length < 1e-6:
        course_east, course_north = east, north
    else:
        course_east, course_north = course_east / length, course_north / length
    # Square to the direction travelled, to the right of it: (north, -east).
    right_east, right_north = course_north, -course_east
    sign = 1.0 if side == "port" else -1.0
    gap_east = sign * ROUNDING_GAP_NM * right_east
    gap_north = sign * ROUNDING_GAP_NM * right_north
    latitude = mark[1] + gap_north / 60.0
    longitude = mark[2] + gap_east / (60.0 * math.cos(math.radians(mark[1])))
    return latitude, longitude


def _direction(
    start: tuple[str, float, float], end: tuple[str, float, float]
) -> tuple[float, float]:
    """The unit vector a leg travels, in east and north, or zero when it does not move."""
    north = end[1] - start[1]
    east = (end[2] - start[2]) * math.cos(math.radians(start[1]))
    length = math.hypot(east, north)
    if length == 0:
        return (0.0, 0.0)
    return (east / length, north / length)


def _rounding_warnings(
    marks: Sequence[tuple[str, float, float]],
    sides: Sequence[str | None],
    roundings: tuple[Rounding, ...],
) -> list[str]:
    """What the route says about the marks whose side it was and was not given."""
    messages = [
        f"the rounding side on '{marks[index][0]}' is not sailed: a route begins and ends on the "
        "mark it is planned from, so that mark's side is the route check's finding, not this "
        "route's"
        for index in (0, len(marks) - 1)
        if index < len(marks) and sides[index] in ("port", "starboard")
    ]
    for rounding in roundings:
        messages.append(
            f"{rounding.name} must be left to {rounding.side}: the route rounds it "
            f"{ROUNDING_GAP_NM:g} NM off the mark on that side, so the line passes it rather than "
            "through it"
        )
    if roundings:
        unstated = [
            name
            for (name, _, _), side in zip(marks, sides, strict=True)
            if side not in ("port", "starboard")
        ]
        if unstated:
            pronoun = "it" if len(unstated) == 1 else "them"
            messages.append(
                f"no rounding side is recorded for {', '.join(unstated)}, so the route was not "
                f"checked against {pronoun}"
            )
    return messages


@dataclass(frozen=True)
class _Shallow:
    """The first sampled point too shallow for the boat, and the depth recorded there.

    `depth_m` is `None` when the grid is inside its box but records no depth area: that is a
    refusal too, because an answer the source did not give is not clear water (SCRUM-845).
    """

    latitude: float
    longitude: float
    depth_m: float | None


def _first_shallow(
    start: LatLon, end: LatLon, depth: DepthGrid, *, include_end: bool = True
) -> tuple[_Shallow | None, int]:
    """The first point of a step that is too shallow, and how many points it could not check.

    Sampled at `LAND_SAMPLE_NM`, the spacing the land test and the route check use, so a step
    cannot jump a cell between two samples. The start is never sampled for the same reason it is not
    sampled for land: it was admitted by the step before it, or it is the mark the race set there.
    `include_end=False` is the last straight line to the finish, whose own cell is allowed to be
    shallow for the same reason a mark may sit on the shoreline.
    """
    steps = max(1, math.ceil(distance_nm(start, end) / LAND_SAMPLE_NM))
    last = steps if include_end else steps - 1
    unchecked = 0
    for index in range(1, last + 1):
        latitude = start[0] + (end[0] - start[0]) * index / steps
        longitude = start[1] + (end[1] - start[1]) * index / steps
        if not depth.covers(latitude, longitude):
            unchecked += 1
            continue
        found = depth.shallow(latitude, longitude)
        if found is None or found < depth.required_m:
            return _Shallow(latitude=latitude, longitude=longitude, depth_m=found), unchecked
    return None, unchecked


def _fan(centre_deg: float, heading_step_deg: float, max_turn_deg: float) -> tuple[float, ...]:
    """The headings this step tries: the centre first, then pairs either side of it.

    Order matters. A candidate that falls in a cell already filled this step is dropped, so trying
    the direct heading first is what makes a tie break towards the mark rather than away from it.
    """
    headings: list[float] = [centre_deg % 360.0]
    offset = heading_step_deg
    while offset <= max_turn_deg + 1e-9:
        headings.append((centre_deg + offset) % 360.0)
        headings.append((centre_deg - offset) % 360.0)
        offset += heading_step_deg
    return tuple(headings)


def _ground_vector(
    heading_deg: float,
    polar: PolarTable,
    reading: Conditions,
    sail_factor: float,
) -> tuple[float, float]:
    """The boat's own vector plus the water's, in east and north knots.

    The polar answers for the angle between the heading and the wind, so the speed depends on where
    the boat is pointed rather than on where the mark is: that is the whole difference between this
    and the fixed track evaluator, which is handed one heading per leg.
    """
    twa = _twa(heading_deg, reading.wind_from_deg)
    polar_speed, _ = polar.speed(twa, reading.wind_knots)
    boat = polar_speed * sail_factor
    boat_east = boat * math.sin(math.radians(heading_deg))
    boat_north = boat * math.cos(math.radians(heading_deg))
    set_deg = math.radians(reading.current_set_deg)
    current_east = reading.current_drift_knots * math.sin(set_deg)
    current_north = reading.current_drift_knots * math.cos(set_deg)
    return boat_east + current_east, boat_north + current_north


def _twa(heading_deg: float, wind_from_deg: float) -> float:
    """The true wind angle for a heading, wrapped to 0–180°."""
    return abs(((heading_deg - wind_from_deg + 180.0) % 360.0) - 180.0)


def _advance(latitude: float, longitude: float, track_deg: float, distance: float) -> LatLon:
    """Dead-reckon a distance along a track, flat over the few miles a step covers.

    A step is a tenth of a mile, so a sphere buys nothing here; the cosine of the latitude is the
    only correction that matters, and `MAX_ABSOLUTE_LATITUDE` keeps it away from zero.
    """
    radians = math.radians(track_deg)
    northing = distance * math.cos(radians) / 60.0
    easting = distance * math.sin(radians) / (60.0 * math.cos(math.radians(latitude)))
    return latitude + northing, longitude + easting


def _cell(
    latitude: float,
    longitude: float,
    origin_lat: float,
    origin_lon: float,
    cell_nm: float,
) -> tuple[int, int]:
    """The coarse cell a position falls in, measured in nautical miles from the start."""
    northing = (latitude - origin_lat) * 60.0
    easting = (longitude - origin_lon) * 60.0 * math.cos(math.radians(origin_lat))
    return math.floor(northing / cell_nm), math.floor(easting / cell_nm)


def _path_nm(points: Sequence[RoutePoint]) -> float:
    """The length of the track actually sailed, point to point."""
    return sum(
        distance_nm(
            (previous.latitude, previous.longitude), (following.latitude, following.longitude)
        )
        for previous, following in zip(points, points[1:], strict=False)
    )
