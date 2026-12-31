"""The shapes a route is made of, the fields it reads, and the geometry its own search uses
(SCRUM-996)."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime
from typing import Protocol

from app.evaluate import (
    Conditions,
    ConditionsAt,
    SailRule,
)
from app.geo import distance_nm
from app.polars import PolarTable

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


def step_for_speed(speed_knots: float, cell_nm: float = DEFAULT_CELL_NM) -> float:
    """The shortest step that leaves a grid cell at this speed, in whole seconds.

    An arrival in the cell it started in is discarded as already reached, so a step shorter than
    the distance the boat covers in it cannot move the frontier at all: every candidate lands in a
    cell another candidate claimed, and the search ends having sailed nowhere (SCRUM-925).

    The speed that answers is the one the leg is actually sailed at, never the polar's fastest
    (SCRUM-1080). A J/120 makes 10.75 kn at its best angle and 5.81 kn on a light-air leg: a step
    sized by the first is 34 s, and at the second the boat covers 0.055 NM of a 0.1 NM cell, so the
    frontier dies on the second step of a four-mile leg.
    """
    if not math.isfinite(speed_knots) or speed_knots <= 0:
        raise ValueError(f"a speed of {speed_knots!r} kn cannot plan a step")
    return math.ceil(cell_nm / speed_knots * 3600.0)


def shortest_step_seconds(polar: PolarTable, cell_nm: float = DEFAULT_CELL_NM) -> float:
    """The shortest step the polar can sail and still leave a grid cell, in whole seconds.

    A floor, not the step a leg is given: `step_for_speed` answers for the speed the leg is sailed
    at, which is what the search needs (SCRUM-1080). The fastest cell is the guard that keeps a
    caller from asking for a step no heading can move.
    """
    fastest = max(speed for row in polar.speeds for speed in row)
    if fastest <= 0:
        raise ValueError("a polar with no speed above 0 kn cannot plan a step")
    return step_for_speed(fastest, cell_nm)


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

# Angles this close to a polar's TWA edge are on the edge: floating-point noise in a bearing must
# not turn a legal board along the edge into a refused heading (SCRUM-1479).
TWA_EDGE_EPS_DEG = 1e-6

# How far past one step a mark may sit and still count as reached on the direct heading: the flat
# step and the great-circle distance differ by a few centimetres over a cell, and without the slack
# the boat would land a hand's width past the mark and sail back to it (SCRUM-1479).
FINISH_ARRIVAL_SLACK_NM = 1e-3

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

    field: str
    points: tuple[RoutePoint, ...]
    distance_nm: float
    duration_seconds: float
    arrived_at: datetime
    steps: int
    candidates: int
    refused: int
    warnings: tuple[str, ...]
    # The sails the line was sailed with, in the order they first appear. One entry when the sail
    # was held, more when the search re-chose it at a heading (SCRUM-1082).
    sails: tuple[str, ...] = ()
    # The sail changes along the selected line (SCRUM-1418): sail name, latitude, longitude and the
    # moment the boat changed. They become `sail_change` waypoints and leg sail changes.
    sail_changes: tuple[tuple[str, float, float, datetime], ...] = ()


@dataclass(frozen=True)
class Rounding:
    """One mark the course gives a side for, and the point the route rounds it at.

    The point is `ROUNDING_GAP_NM` from the mark, on the side that leaves the mark on the side the
    course asks for, so the leg before it and the leg after it both pass it that way. It travels
    with the answer so a saved run pins which marks steered it: a changed side is a different run
    (SCRUM-759). `index` is the mark's position in the course, so the warnings that name it can use
    its number (SCRUM-1031).
    """

    name: str
    side: str
    latitude: float
    longitude: float
    index: int = 0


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
    # The sail this position was reached with. The search carries it forward, so the next step's
    # change penalty is measured against the sail actually in force (SCRUM-1082); the route takes
    # the names from the selected path alone, so a dropped candidate never names a sail.
    sail: SailRule | None = None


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
