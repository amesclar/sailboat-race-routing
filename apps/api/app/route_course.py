"""A whole confirmed course, leg by leg, and the route a plan asks for (SCRUM-996)."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

from app.boat_tuning import (
    LABEL_ADJUSTMENT_FACTOR,
    LABEL_SAIL_CHANGE_PENALTY,
    SAIL_CHANGE_PENALTY_SECONDS_MAX,
)
from app.depth_mask import DepthGrid
from app.evaluate import (
    CHANGE_MARGIN,
    Plan,
    PlannedLeg,
    SailRule,
    TrackPoint,
    bearing_deg,
    called_for_sail,
    choose_sail,
    sail_plan,
    sail_warnings,
)
from app.exports import waypoint_labels
from app.geo import distance_nm
from app.land_mask import LandGrid
from app.manoeuvres import find_manoeuvres
from app.polars import PolarTable
from app.route_checks import _rounding_points, _rounding_warnings
from app.route_engine import route
from app.route_geometry import (
    DEFAULT_CELL_NM,
    DEFAULT_HEADING_STEP_DEG,
    DEFAULT_MAX_EVALUATIONS,
    DEFAULT_MAX_STEPS,
    DEFAULT_MAX_TURN_DEG,
    DEFAULT_STEP_SECONDS,
    MAX_HORIZON_SECONDS,
    Rounding,
    RoutePoint,
    VectorField,
    _twa,
    step_for_speed,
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
    """A confirmed course solved mark to mark: one route per leg, and the sails each leg flew."""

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
    adjustment_factor: float = 1.0,
    sail_change_penalty_seconds: int = 90,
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

    The sail is chosen for the leg's own bearing and the reading at its start, and then the search
    re-chooses it at every step with the same change margin (SCRUM-1082): a boat carried into better
    air flies the sail that air earns, and a header costs it that sail again. Each leg names the
    sails it flew in order, so one sail held over a whole leg is what the warnings say when that is
    what the wind gave.

    `land` and `depth` are handed to every leg unchanged, so one grid of each checks the whole
    course and the schedule cannot be part checked against one source and part against another.

    `step_seconds` is a floor: each leg is stepped at the speed it is sailed at, because a step
    shorter than a grid cell at that speed cannot move the search at all (SCRUM-1080). That speed
    is the ground speed the slowest heading makes, so the current is part of it: a leg sailed into
    the current makes less over the ground than through the water, and a step sized without it
    could not sail up-current at all (SCRUM-1084).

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
    if not math.isfinite(adjustment_factor) or not 0.5 <= adjustment_factor <= 1.5:
        raise ValueError(
            f"{LABEL_ADJUSTMENT_FACTOR} must be between 0.5 and 1.5, not {adjustment_factor!r}"
        )
    if not 0 <= sail_change_penalty_seconds <= SAIL_CHANGE_PENALTY_SECONDS_MAX:
        raise ValueError(
            f"{LABEL_SAIL_CHANGE_PENALTY} must be between 0 and "
            f"{SAIL_CHANGE_PENALTY_SECONDS_MAX} seconds, not {sail_change_penalty_seconds}"
        )
    # The boat and sail age adjustment scales the polar once, here (SCRUM-1206): the step sizing,
    # the search and the mean boat speed all read the adjusted table and no second factor.
    polar = polar.scaled(adjustment_factor)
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
        # The step has to cross a grid cell at the speed this leg is sailed at, not at the speed
        # of the polar's fastest cell: the sail's factor is part of that speed, and a light-air
        # leg stepped at a fast leg's rate cannot move the frontier at all (SCRUM-1080).
        sailed_knots = start_speed * in_force.factor
        # The step has to cross a grid cell at the speed every heading makes good, not only the
        # boat's speed through the water: the current is added to the boat's vector, and a heading
        # that fights it makes less. A step sized from the boat speed alone leaves that heading
        # inside the cell it started in, where the search drops it as dominated, so the frontier
        # dies and the leg is refused — which meant a boat could not sail up-current at all, and
        # the line could not climb north off Salmon Bank against a south-setting tide
        # (SCRUM-1084). The polar's speed at the leg's bearing is an upper bound on that heading's
        # ground speed, so subtracting the drift is the safe side of it.
        slowest_knots = sailed_knots - reading.current_drift_knots
        if slowest_knots > 0:
            wanted_step = step_for_speed(slowest_knots)
        elif sailed_knots > 0:
            # The current can cancel the boat on its slowest heading, and no step moves a heading
            # that makes no ground. The leg is then stepped at the boat's own speed and searched
            # on the headings that do make ground, which is what it did before this fix.
            wanted_step = step_for_speed(sailed_knots)
        else:
            wanted_step = step_seconds
        # A step longer than the plan's horizon can carry is refused by `route`, so the slowest
        # heading takes the longest step the default count allows rather than a horizon the plan
        # would not look along.
        leg_step = max(step_seconds, min(wanted_step, MAX_HORIZON_SECONDS / DEFAULT_MAX_STEPS))
        # The horizon follows the leg rather than a fixed count of steps: a 12 NM beat in a
        # light breeze is hours, and a plan refused because its horizon was shorter than the
        # leg is a refusal a crew cannot act on. Three times the leg at the sail's own speed,
        # floored by whatever the caller asked for, is what is searched.
        reach = distance_nm((from_lat, from_lon), (to_lat, to_lon))
        expected_seconds = reach / max(sailed_knots, 1.0) * 3600.0
        # The default is a horizon and an explicit count is a limit: a caller that passed its
        # own number meant it, and a caller that left the default asked for enough steps to sail
        # the leg it handed over.
        derived = max(DEFAULT_MAX_STEPS, int(3.0 * expected_seconds / leg_step) + 60)
        horizon = derived if max_steps == DEFAULT_MAX_STEPS else max_steps
        result = route(
            points[index - 1],
            points[index],
            polar,
            field,
            starts_at=cursor,
            step_seconds=leg_step,
            heading_step_deg=heading_step_deg,
            max_turn_deg=max_turn_deg,
            cell_nm=cell_nm,
            max_steps=horizon,
            max_evaluations=max_evaluations,
            sail_factor=in_force.factor,
            land=land,
            depth=depth,
            rules=rules,
            in_force=in_force,
            change_margin=change_margin,
            inventory=inventory,
            leg=index,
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
            f"chosen for the leg's course at {twa:.0f}° TWA in {reading.wind_knots:.1f} kn; the "
            f"search re-chose it at each step with a {change_margin:g} margin and flew "
            f"{', '.join(sail_plan(name) for name in result.sails)}",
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
            # The speed of this point is the speed of the sail its own angle calls for, so the
            # mean is not one leg-long factor applied to readings it was not chosen for.
            sail_here = choose_sail(
                rules,
                angle,
                there.wind_knots,
                in_force,
                change_margin,
                index,
                inventory=inventory,
            )
            polar_speeds.append(polar.speed(angle, there.wind_knots)[0] * sail_here.factor)
        # Each point keeps the heading and TWA that steered it, so the tacks and gybes can be
        # found from a saved plan without asking the router again (SCRUM-1124).
        track_points = tuple(
            TrackPoint(
                latitude=point.latitude,
                longitude=point.longitude,
                arrived_at=point.arrived_at,
                heading_deg=point.heading_deg,
                twa_deg=point.twa_deg,
            )
            for point in result.points
        )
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
                points=track_points,
                manoeuvres=tuple(find_manoeuvres(track_points)),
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
    warnings.extend(_rounding_warnings(marks, sides, roundings, labels))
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
    adjustment_factor: float = 1.0,
    sail_change_penalty_seconds: int = 90,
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
        adjustment_factor=adjustment_factor,
        sail_change_penalty_seconds=sail_change_penalty_seconds,
        land=land,
        depth=depth,
        rounding=rounding,
        course_kind=course_kind,
        conditions_note=conditions_note,
        inventory=inventory,
    ).plan
