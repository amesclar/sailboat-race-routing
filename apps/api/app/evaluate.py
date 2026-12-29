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
from collections.abc import Callable, Sequence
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

# A sail change must earn its place by this much speed factor — about 0.16 kt at 8 kt of boatspeed.
CHANGE_MARGIN = 0.02

# The walk advances in this many seconds. Constant conditions make the result analytic, but the
# loop is here so position-dependent wind and current can be dropped in without rewriting the plan.
DEFAULT_STEP_SECONDS = 5.0

# About a metre: two marks closer than this are the same mark entered twice, not a leg to sail.
MIN_LEG_NM = 0.0005

# The water under a leg is read this often: about 18 m, finer than the walk's own step at any speed
# a keelboat makes, so a headland or a shoal narrower than that is the only thing it can miss.
WATER_CHECK_NM = 0.01
# A mark may sit on the shoreline, and the land grid's own cell is about 0.54 nm wide, so the water
# this close to either mark is not the leg's to judge. The route check makes the same allowance: it
# never samples a start mark (SCRUM-1107).
MARK_CLEAR_NM = 0.6
# A long leg costs a lookup per step, so the count is capped: past this the check is coarser rather
# than the plan slower. Six hundred miles still reads every two hundred metres.
MAX_WATER_CHECKS = 5_000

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
class SailRule:
    """One band of the crossover table: which sail to carry, and what it does to the polar speed.

    The bands are inclusive at both ends and the table is read in order, so where two rules touch —
    a leg at exactly 120° — the first one in the table wins. `factor` scales the polar's boatspeed:
    a kite that adds a knot on a reach carries a factor above one, a pinching jib below.
    """

    sail: str
    twa_min: float
    twa_max: float
    tws_min: float
    tws_max: float
    factor: float

    def __post_init__(self) -> None:
        """Refuse a band that cannot match, or a factor that would not scale a speed."""
        if not self.sail:
            raise ValueError("a crossover rule needs a sail")
        for name, value in (
            ("TWA minimum", self.twa_min),
            ("TWA maximum", self.twa_max),
            ("TWS minimum", self.tws_min),
            ("TWS maximum", self.tws_max),
            ("factor", self.factor),
        ):
            if not math.isfinite(value):
                raise ValueError(f"the {name} of {self.sail} is not a finite number")
        if not 0 <= self.twa_min <= self.twa_max <= 180:
            raise ValueError(
                f"{self.sail}: TWA band {self.twa_min}–{self.twa_max} is not inside 0–180°"
            )
        if not 0 <= self.tws_min <= self.tws_max:
            raise ValueError(f"{self.sail}: TWS band {self.tws_min}–{self.tws_max} is not ordered")
        if self.factor <= 0:
            raise ValueError(f"{self.sail}: factor {self.factor} must be positive")

    def covers(self, twa_deg: float, tws_knots: float) -> bool:
        """Whether this rule's bands include the given angle and wind speed."""
        return self.twa_min <= twa_deg <= self.twa_max and self.tws_min <= tws_knots <= self.tws_max


# The name the inventory gives the main; a leg's plan reads 'Main + Genoa 1' from it (SCRUM-867).
MAIN_SAIL = "Mainsail"

# A starting crossover table for the J/120's inventory. It is not fitted to anything: the factors
# are the order sails usually beat each other in — a light kite carries the biggest gain on a run,
# a heavy one the smallest. Every name here is a sail the class carries, because a plan must never
# recommend a sail the boat does not have (SCRUM-632). The 0–52° band names the main in this table
# because the table is about the class; `default_rules_for` relabels it to the largest headsail the
# boat actually carries, since a crew flies a headsail with the main upwind (SCRUM-867). The "this
# leg needs a tack" warning comes from the evaluator's upwind-edge check, not from a sail's name.
DEFAULT_RULES: tuple[SailRule, ...] = (
    SailRule("Mainsail", 0.0, 52.0, 0.0, 60.0, 0.98),
    SailRule("Genoa 4", 52.0, 65.0, 0.0, 60.0, 0.97),
    SailRule("Genoa 3", 65.0, 80.0, 0.0, 60.0, 1.00),
    SailRule("Genoa 2", 80.0, 100.0, 0.0, 18.0, 1.00),
    SailRule("Genoa 3", 80.0, 100.0, 18.0, 60.0, 1.00),
    SailRule("Genoa 1", 100.0, 120.0, 0.0, 60.0, 1.00),
    SailRule("Spinnaker light", 120.0, 180.0, 0.0, 14.0, 1.06),
    SailRule("Spinnaker medium", 120.0, 180.0, 14.0, 20.0, 1.04),
    SailRule("Spinnaker heavy", 120.0, 180.0, 20.0, 60.0, 1.02),
)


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

    course_kind: str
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


def _quoted(names: Sequence[str]) -> str:
    """Render sail names for a message: `'Genoa 1', 'Kite'`."""
    return ", ".join(f"'{name}'" for name in names)


def carried_rules(
    rules: Sequence[SailRule], inventory: Sequence[str] | None
) -> tuple[SailRule, ...]:
    """The table's rules naming a sail the boat carries, in the table's order (SCRUM-976).

    Empty when the boat's inventory names none of the table's sails, which is a boat whose locker
    the table cannot describe: the plan still has to sail, so the caller flies the table's own
    choice and says the sail is not on board rather than refusing the route.
    """
    if inventory is None:
        return tuple(rules)
    carried = {name.strip().casefold() for name in inventory if name.strip()}
    return tuple(rule for rule in rules if rule.sail.strip().casefold() in carried)


def _band_gap(rule: SailRule, tws_knots: float) -> float:
    """How far a sail's wind band is from this wind: 0 inside it, the distance in knots outside."""
    if rule.tws_min <= tws_knots <= rule.tws_max:
        return 0.0
    return min(abs(tws_knots - rule.tws_min), abs(tws_knots - rule.tws_max))


def rules_for_inventory(
    rules: Sequence[SailRule],
    sails: Sequence[str],
    *,
    require_all: bool = False,
) -> tuple[SailRule, ...]:
    """The rules that apply to a boat's inventory, or a refusal naming what it does not carry.

    `require_all` refuses a table that names a sail the boat lacks. Since SCRUM-976 no plan
    refuses for a missing sail: the plan flies the nearest sail the boat carries and says so, so
    the routes that plan for a boat do not ask for this refusal. The function stays for the
    callers that describe why a table does not fit a boat, such as the import preview.

    The starting table is a statement about the class, so `default_rules_for` keeps it whole and
    lets the evaluator choose among the sails the boat carries (SCRUM-976).

    Names are compared after trimming and casefolding: a crew types `Genoa 3` and a certificate
    says `GENOA 3`, and neither spelling should decide whether a boat can plan. Only names are
    compared; a code zero listed as a spinnaker is a different sail to this function.
    """
    inventory = tuple(name.strip() for name in sails if name.strip())
    if not inventory:
        raise ValueError("the boat carries no sails, so no crossover rule can apply")
    carried = {name.casefold() for name in inventory}
    kept: list[SailRule] = []
    missing: list[str] = []
    for rule in rules:
        if rule.sail.strip().casefold() in carried:
            kept.append(rule)
        elif rule.sail not in missing:
            missing.append(rule.sail)
    if missing and (require_all or not kept):
        raise ValueError(
            f"the crossover table names {_quoted(missing)}, which the boat does not carry; "
            f"its inventory is {', '.join(inventory)}"
        )
    return tuple(kept)


def sail_plan(sail: str) -> str:
    """The plan a sail's name stands for: `Main + Genoa 1`, or the main alone (SCRUM-867).

    The main is up on every leg, so the schedule displays it rather than repeating it as a rule.
    One string, written once here, so the screen, the CSV, the GPX and both PDF tables cannot
    disagree about what a leg flies.
    """
    name = sail.strip()
    if name.casefold() == MAIN_SAIL.casefold() or name.casefold() == "main":
        return "Main"
    return f"Main + {name}"


def headsail_for(rules: Sequence[SailRule]) -> str | None:
    """The largest headsail in a table: the one whose band starts farthest aft (SCRUM-867).

    Standard numbering makes sail 1 the biggest, and the table already orders the headsails by the
    angle their band starts at, so "largest" needs no new data. A kite is not a headsail: a run's
    plan names it as `Main + Spinnaker light` from its own band, and it must never be carried
    upwind. Bands that reach 180° are the kites and mark where the headsails stop, so the largest
    headsail is the one whose band starts latest below that line — the smallest headsail's, if the
    boat carries just one.
    """
    kites = [rule.twa_min for rule in rules if rule.twa_max >= 180.0]
    upwind_limit = min(kites) if kites else math.inf
    heads = [
        rule
        for rule in rules
        if rule.sail.strip().casefold() != MAIN_SAIL.casefold() and rule.twa_min < upwind_limit
    ]
    return max(heads, key=lambda rule: rule.twa_min).sail if heads else None


def default_rules_for(sails: Sequence[str]) -> tuple[SailRule, ...]:
    """The whole class table, each leg naming the main with what the boat flies (SCRUM-976).

    The table is not trimmed to the boat's sails any more. Trimming it left a boat with no heavy
    kite with no rule above 20 kt on a run, so the plan refused a leg the crew could still sail —
    slowly, and knowing it. The table stays whole, the evaluator flies the nearest sail the boat
    carries, and the leg says which sail the conditions called for and which one it flew.

    The class table's 0–52° band names the main alone because it is a table about the class. A boat
    the crew named its sails for gets the band relabelled to the largest headsail it carries, so an
    upwind leg reads `Main + Genoa 1`; a boat carrying no headsail keeps the main alone there.
    """
    if not any(name.strip() for name in sails):
        # A boat with no sails at all is not a sail the table lacks: there is nothing to fly.
        raise ValueError("the boat carries no sails, so no crossover rule can apply")
    headsail = headsail_for(carried_rules(DEFAULT_RULES, sails))
    if headsail is None:
        return DEFAULT_RULES
    return tuple(
        replace(rule, sail=headsail)
        if rule.sail.strip().casefold() == MAIN_SAIL.casefold()
        else rule
        for rule in DEFAULT_RULES
    )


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
    course_kind: str = "official",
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
    if course_kind != "verified":
        warnings.append(
            f"the course is {course_kind}, not verified by the crew; "
            "this plan follows a track nobody has confirmed"
        )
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
        course_kind=course_kind,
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


def nearest_sail(rules: Sequence[SailRule], twa_deg: float, tws_knots: float) -> SailRule | None:
    """The rule closest to these conditions when none covers them (SCRUM-976).

    A boat that carries none of the rules covering the conditions still sails: the nearest one
    is the best the locker can say, and the leg warns that the wind is past that sail's range.
    The angle is respected first — a kite is never carried upwind — then the wind band.
    """
    if not rules:
        return None
    same_angle = [rule for rule in rules if rule.twa_min <= twa_deg <= rule.twa_max]
    pool = same_angle or list(rules)
    return min(pool, key=lambda rule: (_band_gap(rule, tws_knots), -rule.factor))


def called_for_sail(rules: Sequence[SailRule], twa_deg: float, tws_knots: float) -> SailRule | None:
    """The sail the conditions call for: the best rule whose band holds them (SCRUM-976)."""
    covering = [rule for rule in rules if rule.covers(twa_deg, tws_knots)]
    return max(covering, key=lambda rule: rule.factor) if covering else None


def sail_warnings(
    index: int,
    from_name: str,
    to_name: str,
    chosen: SailRule,
    called_for: SailRule | None,
    tws_knots: float,
    inventory: Sequence[str] | None,
) -> tuple[str, ...]:
    """What the leg says when it flies a sail the boat lacks, or one past its design (SCRUM-976).

    Two sentences, each about a different risk. The first names both sails when the conditions
    called for one the boat does not carry, so a crew reads why the leg is slower than the class
    table's best. The second says the wind is past the sail's own band, which is the risk the
    crew accepted when it asked for a plan its inventory does not cover (SCRUM-976).
    """
    where = f"leg {index} ({from_name} -> {to_name}):"
    sentences: list[str] = []
    carried = None if inventory is None else {name.strip().casefold() for name in inventory}
    if carried is not None:
        if called_for is not None and called_for.sail.casefold() not in carried:
            # The conditions asked for a sail the boat lacks. The leg names both when it flies
            # another one, and names the missing sail alone when it is all the boat can sail.
            if called_for.sail.casefold() != chosen.sail.casefold():
                sentences.append(
                    f"{where} this leg flies {chosen.sail} instead of {called_for.sail}, "
                    "which is not in the boat's inventory"
                )
            else:
                sentences.append(
                    f"{where} this leg flies {chosen.sail}, which is not in the boat's inventory"
                )
        elif chosen.sail.casefold() not in carried:
            sentences.append(
                f"{where} this leg flies {chosen.sail}, which is not in the boat's inventory"
            )
    if tws_knots > chosen.tws_max:
        sentences.append(
            f"{where} the wind is {tws_knots:.0f} kt, past the {chosen.tws_max:g} kt design "
            f"range of {chosen.sail}"
        )
    return tuple(sentences)


def preferred_sail(
    rules: Sequence[SailRule],
    twa_deg: float,
    tws_knots: float,
    inventory: Sequence[str] | None = None,
) -> SailRule | None:
    """The sail the conditions call for among the ones the boat carries, or None if none covers.

    Shared by the leg's own choice and by the step-by-step walk (SCRUM-1104), so a leg's start and
    a mid-leg step cannot disagree about which sail is best for the same wind.
    """
    covering = [rule for rule in rules if rule.covers(twa_deg, tws_knots)]
    if not covering:
        return None
    on_board = carried_rules(rules, inventory)
    usable = [rule for rule in covering if rule in on_board]
    if usable:
        return max(usable, key=lambda rule: rule.factor)
    return nearest_sail(on_board, twa_deg, tws_knots) or max(covering, key=lambda rule: rule.factor)


def choose_sail(
    rules: Sequence[SailRule],
    twa_deg: float,
    tws_knots: float,
    in_force: SailRule | None,
    change_margin: float,
    leg: int,
    inventory: Sequence[str] | None = None,
) -> SailRule:
    """The sail for one leg, keeping the one in force unless a better one earns the change.

    Public because the router chooses a sail per leg as well (SCRUM-644): one table and one
    change penalty, so a routed leg and a fixed-track leg cannot name different sails for the
    same wind.

    With `inventory`, only the sails the boat carries are chosen (SCRUM-976). A leg the boat has
    no sail for takes the nearest one it does carry rather than refusing the plan; a boat whose
    inventory names none of the table's sails keeps the table's own choice, and its leg warns.
    """
    covering = [rule for rule in rules if rule.covers(twa_deg, tws_knots)]
    if not covering:
        raise ValueError(
            f"leg {leg}: no crossover rule covers {twa_deg:.1f}° TWA in {tws_knots:.1f} kn, "
            "so the leg has no sail"
        )
    best = preferred_sail(rules, twa_deg, tws_knots, inventory)
    if best is None:  # pragma: no cover - the covering list above is empty in that case
        raise ValueError(f"leg {leg}: no crossover rule covers the conditions")
    if in_force is None:
        return best
    current = next((rule for rule in covering if rule.sail == in_force.sail), None)
    if current is None:
        # The sail in force is outside its own band here; carrying it would be a mistake, so the
        # margin does not apply — there is nothing to compare it with.
        return best
    return best if best.factor > current.factor + change_margin else current


@dataclass(frozen=True)
class LegWalk:
    """One leg walked step by step: how long it took, what the boat read at its end, where the
    series ran out under it, and the sails it chose on the way (SCRUM-1103, SCRUM-1104)."""

    seconds: float
    end: Conditions
    short_at: datetime | None
    # The sail in force when the leg ends, the changes made after it started — each with the rule,
    # the seconds since the leg's start and the miles along it — and the first change the margin
    # refused, if one was refused.
    sail: SailRule | None = None
    changes: tuple[tuple[SailRule, float, float], ...] = ()
    suppressed: tuple[SailRule, SailRule, float, float] | None = None


def _ground_speed_for(
    reading: Conditions, leg_bearing: float, polar: PolarTable, factor: float
) -> float:
    """The speed made good on this heading with one reading: the polar, the sail and the drift."""
    twa = abs(((leg_bearing - reading.wind_from_deg + 180.0) % 360.0) - 180.0)
    boat_speed, _ = polar.speed(twa, reading.wind_knots)
    along = reading.current_drift_knots * math.cos(
        math.radians(reading.current_set_deg - leg_bearing)
    )
    return boat_speed * factor + along


class SailAlong:
    """The sail one leg flies, re-chosen at every step of the walk (SCRUM-1104).

    ADR 0005, use case 2: the sail is assessed along the leg, not once at its start, and changes
    when the next one beats the one in force by more than the change margin. The margin is the
    change penalty, so a sail that is a hundredth of a knot faster than the one up does not come
    down; a change the margin refused is remembered, with the gain and the place, so the plan can
    say it happened.

    One table lookup per step is the whole cost: the crossover table is nine bands and the polar is
    already being read there, so a finer walk does not spend a second search.
    """

    def __init__(
        self,
        leg_bearing: float,
        polar: PolarTable,
        rules: Sequence[SailRule],
        in_force: SailRule,
        change_margin: float,
        leg: int,
        start_moment: datetime,
        inventory: Sequence[str] | None = None,
        leg_nm: float = 0.0,
        sail_change_penalty_seconds: int = 0,
    ) -> None:
        self.start_moment = start_moment
        self.leg_bearing = leg_bearing
        self.polar = polar
        self.rules = rules
        self.in_force = in_force
        self.change_margin = change_margin
        self.leg = leg
        self.inventory = inventory
        self.leg_nm = leg_nm
        self.sail_change_penalty_seconds = sail_change_penalty_seconds
        self.changes: list[tuple[SailRule, float, float]] = []
        self.suppressed: tuple[SailRule, SailRule, float, float] | None = None

    def speed(self, reading: Conditions, moment: datetime, covered_nm: float) -> float:
        """The speed made good here, after choosing the sail this reading earns."""
        twa = abs(((self.leg_bearing - reading.wind_from_deg + 180.0) % 360.0) - 180.0)
        candidate = preferred_sail(self.rules, twa, reading.wind_knots, self.inventory)
        if candidate is not None and candidate.sail != self.in_force.sail:
            covering = [rule for rule in self.rules if rule.covers(twa, reading.wind_knots)]
            current = next((rule for rule in covering if rule.sail == self.in_force.sail), None)
            # A sail outside its own band is not worth keeping whatever the margin says, because
            # there is nothing to compare it with; that is the leg's starting choice too.
            if current is None or self._earns_change(current, candidate, reading, covered_nm):
                self.in_force = candidate
                self.changes.append(
                    (candidate, (moment - self.start_moment).total_seconds(), covered_nm)
                )
            elif candidate.factor > current.factor and self.suppressed is None:
                self.suppressed = (
                    candidate,
                    current,
                    candidate.factor - current.factor,
                    covered_nm,
                )
        return _ground_speed_for(reading, self.leg_bearing, self.polar, self.in_force.factor)

    def _earns_change(
        self,
        current: SailRule,
        candidate: SailRule,
        reading: Conditions,
        covered_nm: float,
    ) -> bool:
        """Whether a change beats the margin and still pays after the crew's sail-change time.

        The crew's sail-change time (SCRUM-1206) is charged once per change: the rest of the leg at
        the candidate's speed plus the penalty must beat the rest of the leg at the current sail's
        speed. A zero penalty leaves the margin alone, which is the check the plan always ran.
        """
        if not candidate.factor > current.factor + self.change_margin:
            return False
        if self.sail_change_penalty_seconds <= 0 or self.leg_nm <= 0:
            return True
        remaining = max(0.0, self.leg_nm - covered_nm)
        now = _ground_speed_for(reading, self.leg_bearing, self.polar, current.factor)
        after = _ground_speed_for(reading, self.leg_bearing, self.polar, candidate.factor)
        # The candidate is the faster sail, so it never makes less good than the current one: when
        # the current sail cannot get there at all, any change is worth making.
        if now <= 0:
            return True
        seconds_now = remaining / now * 3600.0
        seconds_after = remaining / after * 3600.0 + self.sail_change_penalty_seconds
        return seconds_after < seconds_now


def _walk_series(
    leg_nm: float,
    series: ConditionsAt,
    started_at: datetime,
    step_seconds: float,
    speed_for: Callable[[Conditions, datetime, float], float],
) -> LegWalk:
    """Advance along a leg in steps, reading the series at the boat's own place and time each step.

    A forecast is not one reading (SCRUM-1103): the boat's moment decides which hours hold it, and
    the series interpolates between the two either side — speed linearly, direction the short way
    round the compass — so a leg longer than a model hour is sailed on the wind that was there.
    The space question is answered with the nearest cell the series has, which for a posted point
    series is the one place it was fetched at.

    `speed_for` answers with the speed the boat makes on the reading it is given, and may choose a
    new sail as it goes (SCRUM-1104). `short_at` is the first moment the boat is past the series.
    Nothing is stood in as a zero there: the series holds its nearest hour, and the leg says the
    forecast is short.
    """
    covered = 0.0
    elapsed = 0.0
    moment = started_at
    reading = series.at(moment)
    short_at: datetime | None = None
    while covered < leg_nm:
        speed = speed_for(reading, moment, covered)
        if not math.isfinite(speed) or speed <= 0:
            raise ValueError(
                f"the leg cannot be made good: {speed:.2f} kn over the ground where the boat is"
            )
        advance = min(speed * step_seconds / 3600.0, leg_nm - covered)
        covered += advance
        elapsed += advance / speed * 3600.0
        moment = started_at + timedelta(seconds=elapsed)
        reading = series.at(moment)
        if short_at is None and not series.covers(moment):
            short_at = moment
    return LegWalk(seconds=elapsed, end=reading, short_at=short_at)


def _water_refusal(
    land: LandGrid | None,
    depth: DepthGrid | None,
    start: LatLon,
    end: LatLon,
    leg_nm: float,
    *,
    strict: bool = False,
) -> str | None:
    """The first point of the leg the boat cannot sail over, or `None` for open water (SCRUM-1107).

    The two grids are the ones the route check reads, and the water close to either mark is not
    judged: a mark the course states may sit at the shoreline, and the leg is read between them.
    Water a grid does not cover is not a refusal — the depth recording has boxes, and outside them
    there is no answer to give, which is not the same as a shoal.
    """
    if land is None and depth is None:
        return None
    steps = min(MAX_WATER_CHECKS, max(1, math.ceil(leg_nm / WATER_CHECK_NM)))
    needed = None if depth is None else depth.required_m
    clear = min(MARK_CLEAR_NM, leg_nm / 3)
    for step in range(1, steps):
        share = step / steps
        # The marks' own water is left out, so a start on a rock is not a leg over land.
        if share * leg_nm < clear or (1 - share) * leg_nm < clear:
            continue
        latitude = start[0] + (end[0] - start[0]) * share
        longitude = start[1] + (end[1] - start[1]) * share
        if land is not None and land.is_land(latitude, longitude):
            return (
                f"the track crosses land at {latitude:.4f}, {longitude:.4f}, "
                f"where the {land.source} calls it shore"
            )
        if depth is not None and needed is not None:
            covered = depth.covers(latitude, longitude)
            found = depth.shallow(latitude, longitude) if covered else None
            if covered and found is not None and found < needed:
                return (
                    f"the water is {found:.1f} m deep at {latitude:.4f}, {longitude:.4f}, "
                    f"shallower than the {needed:.1f} m this boat needs"
                )
            # The baseline plan uses known-depth water only (SCRUM-1419): outside every box, or
            # inside one with no depth area, is unknown depth and not a clear leg.
            if strict and (not covered or found is None):
                return (
                    f"the depth recording has no data at {latitude:.4f}, {longitude:.4f}, "
                    "so the baseline plan does not use this leg"
                )
    return None


def _walk_seconds(leg_nm: float, ground_speed_knots: float, step_seconds: float) -> float:
    """Advance along a leg in fixed steps and return how long it took, in seconds.

    The last step is shortened to land exactly on the mark, so a leg never overshoots its arrival
    the way a plain `while remaining > 0` loop does.
    """
    step_nm = ground_speed_knots * step_seconds / 3600.0
    covered = 0.0
    elapsed = 0.0
    while covered < leg_nm:
        advance = min(step_nm, leg_nm - covered)
        covered += advance
        elapsed += advance / ground_speed_knots * 3600.0
    return elapsed
