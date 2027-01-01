"""The fixed-track evaluator: a given track, one wind, one current, and a timed schedule.

This is the smallest honest planning step (SCRUM-629, split out of SCRUM-599). It does not route:
the track is given, so each leg has one heading, one true wind angle and one boatspeed, and the
only integration is along the leg. What it does is make the chain real — polar in, schedule out —
and it settles three things later work has to live with:

  - **Current acts along the course.** The boat is on a fixed track, so a cross-track set would push
    it off its own line with nothing here steering back. The drift is resolved onto the leg's
    bearing and nothing else; a plan that needs the drift modelled across the track needs the
    router, not this evaluator.
  - **The margin in the crossover table is the change penalty.** A sail changes only when the new
    one beats the one in force by more than `change_margin`, so two rules a hundredth of a knot
    apart do not flap on every leg — the crew would never sail that, and a schedule that says so is
    wrong.
  - **Outside the polar is flagged, never priced as known.** A leg whose angle falls off the table
    keeps the clamped speed, the way the polar itself answers, and carries a warning naming the leg.
    A number nobody measured must not look like one that was.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from typing import Protocol

from app.boat_tuning import (
    LABEL_ADJUSTMENT_FACTOR,
    LABEL_SAIL_CHANGE_PENALTY,
    SAIL_CHANGE_PENALTY_SECONDS_MAX,
)
from app.depth_mask import DepthGrid
from app.exports import waypoint_labels
from app.geo import distance_nm
from app.land_mask import LandGrid
from app.leg_walk import (
    LegWalk as LegWalk,
)
from app.leg_walk import (
    SailAlong as SailAlong,
)
from app.leg_walk import (
    _walk_seconds,
    _walk_series,
    _water_refusal,
)
from app.manoeuvres import Manoeuvre
from app.plan_waypoints import (
    HardWaypoint,
    build_waypoints,
    expand_marks,
)
from app.plan_waypoints import (
    Waypoint as Waypoint,
)
from app.polars import PolarTable
from app.sail_rules import (
    DEFAULT_RULES as DEFAULT_RULES,
)
from app.sail_rules import (
    MAIN_SAIL as MAIN_SAIL,
)
from app.sail_rules import (
    SailRule as SailRule,
)
from app.sail_rules import (
    called_for_sail as called_for_sail,
)
from app.sail_rules import (
    carried_rules as carried_rules,
)
from app.sail_rules import (
    choose_sail as choose_sail,
)
from app.sail_rules import (
    default_rules_for as default_rules_for,
)
from app.sail_rules import (
    headsail_for as headsail_for,
)
from app.sail_rules import (
    nearest_sail as nearest_sail,
)
from app.sail_rules import (
    preferred_sail as preferred_sail,
)
from app.sail_rules import (
    rules_for_inventory as rules_for_inventory,
)
from app.sail_rules import (
    sail_plan as sail_plan,
)
from app.sail_rules import (
    sail_warnings as sail_warnings,
)

# A sail change must earn its place by this much speed factor — about 0.16 kt at 8 kt of boatspeed.
CHANGE_MARGIN = 0.02

# The walk advances in this many seconds. Constant conditions make the result analytic, but the
# loop is here so position-dependent wind and current can be dropped in without rewriting the plan.
DEFAULT_STEP_SECONDS = 5.0

# About a metre: two marks closer than this are the same mark entered twice, not a leg to sail.
MIN_LEG_NM = 0.0005

LatLon = tuple[float, float]


@dataclass(frozen=True)
class Conditions:
    """One wind vector and one current vector, hand entered.

    `wind_from_deg` is the direction the wind blows *from*, the way a forecast gives it.
    `current_set_deg` is the direction the water sets *towards*.
    """

    wind_from_deg: float
    wind_knots: float
    current_set_deg: float
    current_drift_knots: float

    def __post_init__(self) -> None:
        """Refuse a vector that cannot be sailed or cannot be computed."""
        for name, value in (
            ("wind direction", self.wind_from_deg),
            ("wind speed", self.wind_knots),
            ("current set", self.current_set_deg),
            ("current drift", self.current_drift_knots),
        ):
            if not math.isfinite(value):
                raise ValueError(f"{name} {value!r} is not a finite number")
        if not 0 <= self.wind_from_deg <= 360:
            raise ValueError(f"wind direction {self.wind_from_deg} is outside 0–360°")
        if self.wind_knots <= 0:
            raise ValueError(f"wind speed {self.wind_knots} kn must be positive")
        if not 0 <= self.current_set_deg <= 360:
            raise ValueError(f"current set {self.current_set_deg} is outside 0–360°")
        if self.current_drift_knots < 0:
            raise ValueError(f"current drift {self.current_drift_knots} kn cannot be negative")
        # 360° is due north, the same direction as 0°, and a source may give a north-setting
        # current that way: the CO-OPS prediction feed did on 2026-12-11, and refusing it stopped a
        # plan that had nothing wrong with it (SCRUM-1083). Fold it rather than refuse a reading a
        # source gave, and only that value — 360.1 and -0.1 stay off the compass.
        if self.wind_from_deg == 360.0:
            object.__setattr__(self, "wind_from_deg", 0.0)
        if self.current_set_deg == 360.0:
            object.__setattr__(self, "current_set_deg", 0.0)


class ConditionsAt(Protocol):
    """A series a plan walks: the conditions at a moment, and whether that moment is inside it.

    A fetched forecast is a series, not one reading. Sampling it at each leg's start is what makes
    the schedule follow the weather it was built from; `covers` is how the plan knows to say so
    when a leg runs past the end of the hours it was given.
    """

    def at(self, moment: datetime) -> Conditions:
        """The wind and current at a moment, read from the series."""
        ...

    def covers(self, moment: datetime) -> bool:
        """Whether the moment is inside the series rather than held at its nearest end."""
        ...


@dataclass(frozen=True)
class LegSailChange:
    """One sail change inside a leg (SCRUM-1104): what goes up, where, and how long after the start.

    The point is on the chord between the leg's marks, because this evaluator walks a given track
    and has no other line to put it on. `from_seconds` counts from the leg's start, not the plan's,
    so a leg carries the same numbers whatever leg runs before it.
    """

    sail: str
    distance_nm: float
    from_seconds: float
    latitude: float
    longitude: float


@dataclass(frozen=True)
class TrackPoint:
    """One position on the track a leg was sailed along, and the moment it was reached.

    A fixed track's leg carries none of these: its track is the straight line between its marks.
    A routed leg (SCRUM-644) carries the line the router found, with the moment of each point,
    so the GPX can write that line rather than a chord between two marks.
    """

    latitude: float
    longitude: float
    arrived_at: datetime
    # The heading steered and the true wind angle at this point (SCRUM-1124). Absent on a plan
    # saved before the marks were drawn, which therefore carries no tack or gybe mark.
    heading_deg: float | None = None
    twa_deg: float | None = None


@dataclass(frozen=True)
class DepthPlan:
    """One depth plan (SCRUM-1420): its elapsed time, its track, the message and a warning flag."""

    elapsed_seconds: float
    track: tuple[TrackPoint, ...] = ()
    message: str | None = None
    warning: bool = False


@dataclass(frozen=True)
class DepthPlans:
    """The baseline and alternate depth plans and the one shown by default (SCRUM-1420)."""

    baseline: DepthPlan | None = None
    alternate: DepthPlan | None = None
    shown: str | None = None


@dataclass(frozen=True)
class PlannedLeg:
    """One leg of the schedule: what the boat sails, at what angle, and when it arrives.

    `from_waypoint`/`to_waypoint` are the `M01..Mnn` mark labels the exports use, carried here so
    the plan JSON, the GPX and the CSV name a mark the same way (see `app.exports.waypoint_labels`).
    Plan waypoints carry their own `WPnn` ids (SCRUM-1462).
    `points` is empty for a fixed track and holds the solved line for a routed leg.
    """

    index: int
    from_waypoint: str
    to_waypoint: str
    from_mark: str
    to_mark: str
    bearing_deg: float
    distance_nm: float
    twa_deg: float
    tws_knots: float
    wind_from_deg: float
    current_set_deg: float
    current_drift_knots: float
    boat_speed_knots: float
    ground_speed_knots: float
    sail: str
    outside_range: bool
    started_at: datetime
    arrived_at: datetime
    warnings: tuple[str, ...] = ()
    points: tuple[TrackPoint, ...] = ()
    # The tacks and gybes the routed leg makes on its points (SCRUM-1124). Empty on a walked leg
    # and on one that holds a straight line.
    manoeuvres: tuple[Manoeuvre, ...] = ()
    # The sail changes the leg makes after it starts (SCRUM-1104): the wind turns under the boat
    # and the table earns a change mid-leg. `sail` is still what the leg starts with, so a chip
    # at a mark and a change after it read as two different facts.
    sail_changes: tuple[LegSailChange, ...] = ()
    # The wind at the leg's arrival (SCRUM-1103): a leg longer than a model hour can read a
    # different wind at each end, so both ends are carried. Absent on a routed leg and on a plan
    # saved before the wind was sampled along the leg, which held one hour for the whole leg.
    end_wind_from_deg: float | None = None
    end_tws_knots: float | None = None
    # `planned`, `gap` or `provisional` (SCRUM-1105). A gap is a leg the water will not let the
    # boat sail; the legs after it are estimated, and the plan says so.
    state: str = "planned"


@dataclass(frozen=True)
class Gap:
    """A leg the boat cannot sail as drawn: the step the water would not let it make.

    The crew moves the marks either side of it; the plan still comes back, marked incomplete,
    because a schedule with a hole named is more use than a refusal (SCRUM-1105).
    """

    index: int
    from_waypoint: str
    to_waypoint: str
    reason: str


# The owner's words for the legs after a gap (SCRUM-1105): a guess that is not labelled reads as a
# schedule. Every plan and sheet that carries a gap carries this sentence.
GAP_SENTENCE = 'These legs are estimated. Please update the segment marked "Gap" and replan.'


@dataclass(frozen=True)
class Plan:
    """The whole schedule: every leg in order, the totals, and what a reader must not trust."""

    legs: tuple[PlannedLeg, ...]
    distance_nm: float
    duration_seconds: float
    arrived_at: datetime
    warnings: tuple[str, ...]
    # The legs the water blocked, in order. Empty is a plan that can be sailed as drawn.
    gaps: tuple[Gap, ...] = ()
    # The planner's waypoints (SCRUM-1418): start behind the line, tacks, gybes, sail changes and
    # user-moved waypoints, in track order.
    waypoints: tuple[Waypoint, ...] = ()
    # The depth plans (SCRUM-1420): T1 carries the baseline; T3 (SCRUM-1419) adds the alternate.
    depth_plans: DepthPlans = DepthPlans()


def bearing_deg(start: LatLon, end: LatLon) -> float:
    """The initial great-circle bearing from `start` to `end`, in degrees true."""
    lat1, lon1 = math.radians(start[0]), math.radians(start[1])
    lat2, lon2 = math.radians(end[0]), math.radians(end[1])
    delta = lon2 - lon1
    east = math.sin(delta) * math.cos(lat2)
    north = math.cos(lat1) * math.sin(lat2) - math.sin(lat1) * math.cos(lat2) * math.cos(delta)
    return (math.degrees(math.atan2(east, north)) + 360.0) % 360.0


def evaluate(
    marks: Sequence[tuple[str, float, float]],
    polar: PolarTable,
    conditions: Conditions | ConditionsAt,
    rules: Sequence[SailRule] = DEFAULT_RULES,
    *,
    starts_at: datetime,
    step_seconds: float = DEFAULT_STEP_SECONDS,
    change_margin: float = CHANGE_MARGIN,
    adjustment_factor: float = 1.0,
    sail_change_penalty_seconds: int = 90,
    conditions_note: str | None = None,
    inventory: Sequence[str] | None = None,
    land: LandGrid | None = None,
    depth: DepthGrid | None = None,
    hard_waypoints: Sequence[HardWaypoint] = (),
    strict_depth: bool = False,
) -> Plan:
    """Walk a course in order and return the schedule, or refuse with a message naming the leg.

    Every refusal here is a leg that cannot be sailed as given — too short to be a leg, faster than
    the water would allow, or with no sail in the crossover table — because a schedule with a hole
    in it is worse than a refusal that says which leg and why.

    Conditions may be one vector for the whole plan or a series read at the boat's own place and
    time as it walks each leg (SCRUM-1103). The second is what a fetched forecast is: a plan walked
    on one reading hides the build or the back that happens between marks, which is exactly what a
    crew is planning around.

    `inventory` is the sails the boat carries. It never refuses a leg (SCRUM-976): the leg flies
    the nearest sail the boat has, and its warnings name the sail the conditions called for and
    the wind past the chosen sail's design range. Without it, the table is taken as the boat's.

    `land` and `depth` are the grids the route check reads (SCRUM-1107). A leg that crosses land,
    or water shallower than the boat needs, is a gap like one the wind cannot make, with a reason
    that names which of the three stopped it. A grid not given is not checked: an asset that
    cannot be read must not turn every leg into a gap.
    """
    if len(marks) < 2:
        raise ValueError("a course needs at least two marks to have a leg")
    if starts_at.tzinfo is None or starts_at.utcoffset() is None:
        raise ValueError("starts_at must carry a timezone; times are stored and compared in UTC")
    if not math.isfinite(step_seconds) or step_seconds <= 0:
        raise ValueError(f"step {step_seconds!r} must be a positive number of seconds")
    if not 0 <= change_margin < 1:
        raise ValueError(f"change margin {change_margin} must be at least 0 and below 1")
    if not math.isfinite(adjustment_factor) or not 0.5 <= adjustment_factor <= 1.5:
        raise ValueError(
            f"{LABEL_ADJUSTMENT_FACTOR} must be between 0.5 and 1.5, not {adjustment_factor!r}"
        )
    if not 0 <= sail_change_penalty_seconds <= SAIL_CHANGE_PENALTY_SECONDS_MAX:
        raise ValueError(
            f"{LABEL_SAIL_CHANGE_PENALTY} must be between 0 and "
            f"{SAIL_CHANGE_PENALTY_SECONDS_MAX} seconds, not {sail_change_penalty_seconds}"
        )
    if not rules:
        raise ValueError("the crossover table is empty; a leg cannot be given a sail")

    # The boat and sail age adjustment scales the polar once, here (SCRUM-1206): every speed both
    # the fixed track and its sail walk read is the adjusted table's, never a second factor.
    polar = polar.scaled(adjustment_factor)
    legs: list[PlannedLeg] = []
    warnings: list[str] = []
    in_force: SailRule | None = None
    cursor = starts_at

    # A hard waypoint is a point the track must pass: the walk goes through it before the leg's
    # mark, in the order the request gives (SCRUM-1418).
    stops = expand_marks(marks, hard_waypoints)
    labels = waypoint_labels([name for name, _, _ in stops])
    gaps: list[Gap] = []
    for index, (previous, following) in enumerate(zip(stops, stops[1:], strict=False), start=1):
        # A leg after a gap is a guess, and says so (SCRUM-1105).
        provisional = bool(gaps)
        from_name, from_lat, from_lon = previous
        to_name, to_lat, to_lon = following
        leg_distance = distance_nm((from_lat, from_lon), (to_lat, to_lon))
        if leg_distance < MIN_LEG_NM:
            raise ValueError(
                f"leg {index} ({from_name} -> {to_name}) is shorter than a metre; "
                "the same mark is in the course twice"
            )
        leg_bearing = bearing_deg((from_lat, from_lon), (to_lat, to_lon))
        leg_warnings: list[str] = []
        if isinstance(conditions, Conditions):
            leg_conditions = conditions
        else:
            if not conditions.covers(cursor):
                leg_warnings.append(
                    f"leg {index} starts at {cursor:%Y-%m-%d %H:%M} UTC, outside the posted "
                    "series; the nearest hour is held rather than extrapolated"
                )
            try:
                leg_conditions = conditions.at(cursor)
            except ValueError as error:
                raise ValueError(f"leg {index}: {error}") from error
        twa = abs(((leg_bearing - leg_conditions.wind_from_deg + 180.0) % 360.0) - 180.0)
        tws = leg_conditions.wind_knots
        in_force = choose_sail(rules, twa, tws, in_force, change_margin, index, inventory=inventory)
        leg_warnings.extend(
            sail_warnings(
                index,
                from_name,
                to_name,
                in_force,
                called_for_sail(rules, twa, tws),
                tws,
                inventory,
            )
        )
        polar_speed, outside = polar.speed(twa, tws)
        boat_speed = polar_speed * in_force.factor
        along = leg_conditions.current_drift_knots * math.cos(
            math.radians(leg_conditions.current_set_deg - leg_bearing)
        )
        ground_speed = boat_speed + along
        # A step the water will not let the boat make is a gap, not the end of the plan
        # (SCRUM-1105): the marks either side are the ones the crew moves, and the legs after it
        # are estimated. Nothing is invented to fill the hole.
        # Land and shallow water stop a leg the same way a current the boat cannot beat does
        # (SCRUM-1107): the water is read along the chord at the grids the route check uses, so a
        # plan and a check of the same course cannot disagree about what is sailable.
        gap_reason: str | None = _water_refusal(
            land,
            depth,
            (from_lat, from_lon),
            (to_lat, to_lon),
            leg_distance,
            strict=strict_depth,
        )
        if gap_reason is None and ground_speed <= 0:
            gap_reason = (
                f"the boat makes {boat_speed:.2f} kn through the water against "
                f"{along:.2f} kn of current"
            )
        if outside:
            if twa < polar.twa[0]:
                # No keelboat holds a heading inside its own upwind edge. The clamped speed is the
                # best the table can say, but the leg as drawn has to be tacked, which changes the
                # track this evaluator was given — say that instead of letting the number stand.
                reason = (
                    f"a boat cannot hold {twa:.0f}° TWA, so this leg needs a tack as drawn; "
                    f"the speed is the {polar.twa[0]:.0f}° edge"
                )
            else:
                reason = "the speed is the table's nearest edge"
            leg_warnings.append(
                f"leg {index} ({from_name} -> {to_name}): no polar data at "
                f"{twa:.0f}° TWA in {tws:.1f} kn — {reason}"
            )
        # The wind is read where and when the boat is, not once at the leg's start (SCRUM-1103):
        # the leg is walked in steps, each reading the series at its own moment, so a forecast that
        # builds or backs between the marks moves the arrival instead of being held at the gun.
        end_reading: Conditions | None = None
        if gap_reason is not None:
            elapsed = 0.0
            sail_changes: tuple[LegSailChange, ...] = ()
        elif isinstance(conditions, Conditions):
            elapsed = _walk_seconds(leg_distance, ground_speed, step_seconds)
            sail_changes = ()
        else:
            sailing = SailAlong(
                leg_bearing,
                polar,
                rules,
                in_force,
                change_margin,
                index,
                cursor,
                inventory=inventory,
                leg_nm=leg_distance,
                sail_change_penalty_seconds=sail_change_penalty_seconds,
            )
            try:
                walked = _walk_series(
                    leg_distance,
                    conditions,
                    cursor,
                    step_seconds,
                    sailing.speed,
                )
            except ValueError as error:
                # The walk stopped: the water will not let the boat make a step. That is this
                # leg's gap, and the legs after it are estimated (SCRUM-1105).
                gap_reason = str(error)
                walked = LegWalk(seconds=0.0, end=leg_conditions, short_at=None)
            walked = replace(
                walked,
                sail=sailing.in_force,
                changes=tuple(sailing.changes),
                suppressed=sailing.suppressed,
            )
            elapsed = walked.seconds
            # The speed a reader sees is the one made good over the whole leg, because the wind
            # moved under the boat; the leg's boat speed stays the reading at its start. A walk
            # that stopped has no time to divide by.
            ground_speed = leg_distance / elapsed * 3600.0 if elapsed > 0 else 0.0
            end_reading = walked.end
            if walked.short_at is not None:
                leg_warnings.append(
                    f"leg {index} ({from_name} -> {to_name}): the boat runs past the posted series "
                    f"at {walked.short_at:%H:%M} UTC, so the forecast is short there; the last "
                    "hour is held rather than extrapolated"
                )
            for changed, seconds, at_nm in walked.changes:
                leg_warnings.append(
                    f"leg {index} ({from_name} -> {to_name}): changes to {sail_plan(changed.sail)} "
                    f"at {at_nm:.1f} nm, {_minutes(seconds)} after the leg starts"
                )
            if walked.suppressed is not None:
                better, held, gain, at_nm = walked.suppressed
                leg_warnings.append(
                    f"leg {index} ({from_name} -> {to_name}): keeps {sail_plan(held.sail)} "
                    f"at {at_nm:.1f} nm, where {sail_plan(better.sail)} was {gain:.1%} "
                    f"faster, inside the {change_margin:.0%} change margin"
                )
            sail_changes = tuple(
                LegSailChange(
                    sail=sail_plan(changed.sail),
                    distance_nm=round(at_nm, 3),
                    from_seconds=round(seconds, 1),
                    latitude=round(from_lat + (to_lat - from_lat) * at_nm / leg_distance, 6),
                    longitude=round(from_lon + (to_lon - from_lon) * at_nm / leg_distance, 6),
                )
                for changed, seconds, at_nm in walked.changes
            )
        if gap_reason is not None:
            # The leg is recorded as a hole rather than sailed at zero knots, and the clock does
            # not move: the boat is still at the mark before the gap (SCRUM-1105).
            gaps.append(Gap(index, labels[index - 1], labels[index], gap_reason))
            leg_warnings.append(f"leg {index} ({from_name} -> {to_name}) is a gap: {gap_reason}")
            warnings.extend(leg_warnings)
            legs.append(
                PlannedLeg(
                    index=index,
                    from_waypoint=labels[index - 1],
                    to_waypoint=labels[index],
                    from_mark=from_name,
                    to_mark=to_name,
                    bearing_deg=round(leg_bearing, 2),
                    distance_nm=round(leg_distance, 4),
                    twa_deg=round(twa, 2),
                    tws_knots=round(tws, 2),
                    wind_from_deg=round(leg_conditions.wind_from_deg, 2),
                    current_set_deg=round(leg_conditions.current_set_deg, 2),
                    current_drift_knots=round(leg_conditions.current_drift_knots, 2),
                    boat_speed_knots=round(boat_speed, 3),
                    ground_speed_knots=0.0,
                    sail=sail_plan(in_force.sail),
                    outside_range=outside,
                    started_at=cursor,
                    arrived_at=cursor,
                    warnings=tuple(leg_warnings),
                    state="gap",
                )
            )
            continue
        # The leg's own sentences go on the leg and on the plan's flat list in one step, so the
        # screen can put one beside its row while the GPX, CSV and JSON keep saying it once.
        warnings.extend(leg_warnings)
        arrived = round_to_second(cursor + timedelta(seconds=elapsed))
        legs.append(
            PlannedLeg(
                index=index,
                from_waypoint=labels[index - 1],
                to_waypoint=labels[index],
                from_mark=from_name,
                to_mark=to_name,
                bearing_deg=round(leg_bearing, 2),
                distance_nm=round(leg_distance, 4),
                twa_deg=round(twa, 2),
                tws_knots=round(tws, 2),
                wind_from_deg=round(leg_conditions.wind_from_deg, 2),
                current_set_deg=round(leg_conditions.current_set_deg, 2),
                current_drift_knots=round(leg_conditions.current_drift_knots, 2),
                boat_speed_knots=round(boat_speed, 3),
                ground_speed_knots=round(ground_speed, 3),
                sail=sail_plan(in_force.sail),
                outside_range=outside,
                started_at=cursor,
                arrived_at=arrived,
                warnings=tuple(leg_warnings),
                end_wind_from_deg=(
                    None if end_reading is None else round(end_reading.wind_from_deg, 2)
                ),
                end_tws_knots=None if end_reading is None else round(end_reading.wind_knots, 2),
                sail_changes=sail_changes,
                state="provisional" if provisional else "planned",
            )
        )
        cursor = arrived

    if gaps:
        # The owner's words (SCRUM-1105): the crew moves the marks either side of the hole, and a
        # plan with a hole in it reads as incomplete rather than as a schedule.
        warnings.append(GAP_SENTENCE)
    # A plan built on an archived forecast is a different promise from one built on a forecast for
    # tomorrow, and a crew reading only the JSON must not have to guess which.
    if conditions_note:
        warnings.append(conditions_note)

    arrivals = {leg.to_mark: leg.arrived_at for leg in legs}
    events: list[tuple[datetime, str, str | None, float, float, bool]] = [
        (
            arrivals.get(waypoint.id, starts_at),
            "user",
            waypoint.id,
            waypoint.latitude,
            waypoint.longitude,
            True,
        )
        for waypoint in hard_waypoints
    ]
    for leg in legs:
        events.extend(
            (
                leg.started_at + timedelta(seconds=change.from_seconds),
                "sail_change",
                None,
                change.latitude,
                change.longitude,
                False,
            )
            for change in leg.sail_changes
        )
    total = sum(leg.distance_nm for leg in legs)
    return Plan(
        legs=tuple(legs),
        distance_nm=round(total, 4),
        duration_seconds=round((cursor - starts_at).total_seconds(), 3),
        arrived_at=cursor,
        warnings=tuple(warnings),
        gaps=tuple(gaps),
        waypoints=build_waypoints(marks, events),
    )


def _minutes(seconds: float) -> str:
    """A change's moment in the words the other sentences use: `45 min`, or `1 h 05 min`."""
    total = max(0, round(seconds / 60))
    if total < 60:
        return f"{total} min"
    return f"{total // 60} h {total % 60:02d} min"


def round_to_second(moment: datetime) -> datetime:
    """Round to the nearest second: a schedule is read to the second, not to the microsecond.

    Public because the router rounds its arrival the same way; two roundings a second apart would
    make the route and the schedule it belongs to disagree about the same mark.
    """
    return (moment + timedelta(microseconds=500_000)).replace(microsecond=0)
