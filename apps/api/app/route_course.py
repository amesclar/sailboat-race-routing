"""A whole confirmed course, leg by leg, and the route a plan asks for (SCRUM-996)."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import datetime, timedelta

from app.boat_tuning import (
    LABEL_ADJUSTMENT_FACTOR,
    LABEL_SAIL_CHANGE_PENALTY,
    LABEL_TACK_GYBE_PENALTY,
    SAIL_CHANGE_PENALTY_SECONDS_MAX,
    TACK_GYBE_PENALTY_SECONDS_MAX,
)
from app.depth_mask import DepthGrid
from app.evaluate import (
    CHANGE_MARGIN,
    LegSailChange,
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
from app.plan_waypoints import (
    HardWaypoint,
    assign_hard_waypoints,
    build_waypoints,
)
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
    TWA_EDGE_EPS_DEG,
    Rounding,
    Route,
    RoutePoint,
    VectorField,
    _twa,
    shortest_step_seconds,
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
    """A course solved mark to mark: one route per leg, and the sails each leg flew."""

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
    tack_gybe_penalty_seconds: int = 0,
    land: LandGrid | None = None,
    depth: DepthGrid | None = None,
    rounding: Sequence[str | None] = (),
    roles: Sequence[str] = (),
    hard_waypoints: Sequence[HardWaypoint] = (),
    strict_depth: bool = False,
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
    if not 0 <= tack_gybe_penalty_seconds <= TACK_GYBE_PENALTY_SECONDS_MAX:
        raise ValueError(
            f"{LABEL_TACK_GYBE_PENALTY} must be between 0 and "
            f"{TACK_GYBE_PENALTY_SECONDS_MAX} seconds, not {tack_gybe_penalty_seconds}"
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
    if roles and len(roles) != len(marks):
        raise ValueError(
            f"roles has {len(roles)} entries for {len(marks)} marks; a role belongs to one mark"
        )
    # The points the legs are solved between: each mark, or the point it is rounded at.
    points, roundings = _rounding_points(marks, sides)

    labels = waypoint_labels([name for name, _, _ in marks])
    legs: list[RoutedLeg] = []
    planned: list[PlannedLeg] = []
    notices: list[str] = []
    events: list[tuple[datetime, str, str | None, float, float, bool]] = []
    in_force: SailRule | None = None
    # The sail the previous leg finished with, after its own changes: a new leg that starts on a
    # different sail records that change at the leg's start, on the leg that uses the new sail
    # (SCRUM-1460).
    previous_last_sail: str | None = None
    cursor = starts_at
    hard_assigned = assign_hard_waypoints(marks, hard_waypoints)
    for index, (previous, following) in enumerate(zip(marks, marks[1:], strict=False), start=1):
        from_name, from_lat, from_lon = previous
        to_name, to_lat, to_lon = following
        leg_started = cursor
        reading = field.at(from_lat, from_lon, cursor)
        bearing = bearing_deg((from_lat, from_lon), (to_lat, to_lon))
        twa = _twa(bearing, reading.wind_from_deg)
        in_force = choose_sail(
            rules, twa, reading.wind_knots, in_force, change_margin, index, inventory=inventory
        )
        start_speed, outside = polar.speed(twa, reading.wind_knots)
        # The marks are constraints on the course; the leg is solved from the previous rounding
        # point (or mark) through any hard waypoint of this leg, in the order the user gave them
        # (SCRUM-1418). A leg with no hard waypoint is one search, as before.
        stops: list[tuple[str, float, float]] = [
            points[index - 1],
            *(
                (waypoint.id, waypoint.latitude, waypoint.longitude)
                for waypoint in hard_assigned[index - 1]
            ),
            points[index],
        ]
        seg_points: list[RoutePoint] = []
        seg_changes: list[LegSailChange] = []
        seg_warnings: list[str] = []
        seg_sails: list[str] = []
        # A leg that starts on a sail the leg before did not finish with changes at its own start:
        # the mark (or rounding point) and the leg's start moment (SCRUM-1460).
        leg_start_sail = sail_plan(in_force.sail)
        if previous_last_sail is not None and previous_last_sail != leg_start_sail:
            start_latitude, start_longitude = points[index - 1][1], points[index - 1][2]
            seg_changes.append(
                LegSailChange(
                    sail=leg_start_sail,
                    distance_nm=0.0,
                    from_seconds=0.0,
                    latitude=round(start_latitude, 6),
                    longitude=round(start_longitude, 6),
                )
            )
            events.append(
                (
                    leg_started,
                    "sail_change",
                    None,
                    round(start_latitude, 6),
                    round(start_longitude, 6),
                    False,
                )
            )
        total_distance = 0.0
        total_seconds = 0.0
        total_steps = 0
        total_candidates = 0
        total_refused = 0
        last_field = field.describe()
        seg_cursor = cursor
        sailing = in_force
        for segment, (a, b) in enumerate(zip(stops, stops[1:], strict=False)):
            here = field.at(a[1], a[2], seg_cursor)
            seg_bearing = bearing_deg((a[1], a[2]), (b[1], b[2]))
            seg_twa = _twa(seg_bearing, here.wind_from_deg)
            sailing = choose_sail(
                rules, seg_twa, here.wind_knots, sailing, change_margin, index, inventory=inventory
            )
            # The step has to cross a grid cell at the speed this leg is sailed at, not at the speed
            # of the polar's fastest cell, and the current is part of the speed the slowest heading
            # makes good (SCRUM-1080, SCRUM-1084).
            sailed_knots = polar.speed(seg_twa, here.wind_knots)[0] * sailing.factor
            slowest_knots = sailed_knots - here.current_drift_knots
            if (
                seg_twa < polar.twa[0] - TWA_EDGE_EPS_DEG
                or seg_twa > polar.twa[-1] + TWA_EDGE_EPS_DEG
            ):
                # A leg whose bearing is inside the polar's edge is sailed by tacking or gybing
                # at the edge angle (SCRUM-1479): size the step by the ground the boat makes
                # good along the bearing on that board, not by the clamped straight-line speed,
                # so one board leaves the grid cell it started in.
                edge = polar.twa[0] if seg_twa < polar.twa[0] else polar.twa[-1]
                board = math.cos(math.radians(min(edge, 180.0 - edge)))
                made_good = polar.speed(edge, here.wind_knots)[0] * sailing.factor * board + (
                    here.current_drift_knots
                    * math.cos(math.radians(here.current_set_deg - seg_bearing))
                )
                if made_good > 0:
                    wanted_step = max(
                        step_for_speed(made_good), shortest_step_seconds(polar, cell_nm)
                    )
                else:
                    wanted_step = step_for_speed(max(slowest_knots, sailed_knots, 0.1))
            elif slowest_knots > 0:
                wanted_step = step_for_speed(slowest_knots)
            elif sailed_knots > 0:
                wanted_step = step_for_speed(sailed_knots)
            else:
                wanted_step = step_seconds
            leg_step = max(step_seconds, min(wanted_step, MAX_HORIZON_SECONDS / DEFAULT_MAX_STEPS))
            reach = distance_nm((a[1], a[2]), (b[1], b[2]))
            expected_seconds = reach / max(sailed_knots, 1.0) * 3600.0
            derived = max(DEFAULT_MAX_STEPS, int(3.0 * expected_seconds / leg_step) + 60)
            horizon = derived if max_steps == DEFAULT_MAX_STEPS else max_steps
            result = route(
                a,
                b,
                polar,
                field,
                starts_at=seg_cursor,
                step_seconds=leg_step,
                heading_step_deg=heading_step_deg,
                max_turn_deg=max_turn_deg,
                cell_nm=cell_nm,
                max_steps=horizon,
                max_evaluations=max_evaluations,
                sail_factor=sailing.factor,
                land=land,
                depth=depth,
                rules=rules,
                in_force=sailing,
                change_margin=change_margin,
                inventory=inventory,
                leg=index,
                strict_depth=strict_depth,
                tack_gybe_penalty_seconds=tack_gybe_penalty_seconds,
            )
            last_field = result.field
            first = list(result.points) if not seg_points else list(result.points)[1:]
            final_segment = segment == len(stops) - 2
            for name, latitude, longitude, at in result.sail_changes:
                # A change the final hop into the leg's arrival mark creates is not an intra-leg
                # change: the next leg's start sail carries it, and the finish has no waypoint
                # (SCRUM-1460).
                if final_segment and at == result.arrived_at:
                    continue
                seg_changes.append(
                    LegSailChange(
                        sail=sail_plan(name),
                        distance_nm=round(total_distance + _along_nm(result.points, at), 3),
                        from_seconds=round((at - leg_started).total_seconds(), 1),
                        latitude=round(latitude, 6),
                        longitude=round(longitude, 6),
                    )
                )
            seg_points.extend(first)
            total_distance += result.distance_nm
            total_seconds += (result.arrived_at - seg_cursor).total_seconds()
            total_steps += result.steps
            total_candidates += result.candidates
            total_refused += result.refused
            seg_warnings.extend(item for item in result.warnings if item not in seg_warnings)
            seg_sails.extend(name for name in result.sails if name not in seg_sails)
            if segment < len(stops) - 2:
                waypoint = hard_assigned[index - 1][segment]
                events.append(
                    (
                        result.arrived_at,
                        "user",
                        waypoint.id,
                        waypoint.latitude,
                        waypoint.longitude,
                        True,
                    )
                )
            seg_cursor = result.arrived_at
        if index == len(marks) - 1 and roles and roles[-1] == "finish" and len(seg_points) >= 2:
            # End the track a short distance across the finish line (SCRUM-1465): continue on
            # the last waypoint's bearing past the finish mark. No waypoint is added there; the
            # finish stays a mark.
            seg_points.append(_past_finish(seg_points))
        result = Route(
            field=last_field,
            points=tuple(seg_points),
            distance_nm=round(total_distance, 4),
            duration_seconds=round(total_seconds, 3),
            arrived_at=seg_cursor,
            steps=total_steps,
            candidates=total_candidates,
            refused=total_refused,
            warnings=tuple(seg_warnings),
            sails=tuple(seg_sails),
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
        manoeuvres = tuple(find_manoeuvres(track_points))
        for manoeuvre in manoeuvres:
            events.append(
                (
                    manoeuvre.arrived_at,
                    manoeuvre.kind,
                    None,
                    manoeuvre.latitude,
                    manoeuvre.longitude,
                    False,
                )
            )
        for change in seg_changes:
            if change.from_seconds == 0.0 and change.distance_nm == 0.0:
                # The leg-start change already has its event, at the leg's start moment.
                continue
            events.append(
                (
                    leg_started + timedelta(seconds=change.from_seconds),
                    "sail_change",
                    None,
                    change.latitude,
                    change.longitude,
                    False,
                )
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
                manoeuvres=manoeuvres,
                sail_changes=tuple(seg_changes),
            )
        )
        previous_last_sail = seg_changes[-1].sail if seg_changes else leg_start_sail
        cursor = result.arrived_at

    warnings: list[str] = []
    warnings.append(field.describe())
    warnings.append(
        f"the route is solved leg by leg between {len(marks)} marks, each leg on a {cell_nm:g} NM "
        f"grid at {heading_step_deg:g}° heading steps; a finer grid is a different, more "
        "expensive answer"
    )
    warnings.extend(_rounding_warnings(marks, sides, roundings, labels))
    warnings.extend(notices)
    # The plan and the sheet carry the leg warnings too (SCRUM-1465), as the walked plan does,
    # so a flagged leg's reason reaches the GPX, CSV and print without a second list.
    for leg in planned:
        for warning in leg.warnings:
            if warning not in warnings:
                warnings.append(warning)
    if conditions_note:
        warnings.append(conditions_note)

    plan = Plan(
        legs=tuple(planned),
        distance_nm=round(sum(leg.distance_nm for leg in planned), 4),
        duration_seconds=round((cursor - starts_at).total_seconds(), 3),
        arrived_at=cursor,
        warnings=tuple(warnings),
        waypoints=build_waypoints(marks, events),
    )
    return RoutedCourse(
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


FINISH_BEYOND_NM = 0.05


def _past_finish(points: Sequence[RoutePoint]) -> RoutePoint:
    """One point a short distance past the finish mark, on the last waypoint's bearing."""
    before, end = points[-2], points[-1]
    north = end.latitude - before.latitude
    east = (end.longitude - before.longitude) * math.cos(math.radians(end.latitude))
    length = math.hypot(east, north)
    scale = FINISH_BEYOND_NM / length if length else 0.0
    latitude = end.latitude + north * scale / 60.0
    longitude = end.longitude + east * scale / (60.0 * math.cos(math.radians(end.latitude)))
    return replace(
        end,
        index=end.index + 1,
        latitude=round(latitude, 6),
        longitude=round(longitude, 6),
    )


def _along_nm(points: Sequence[RoutePoint], moment: datetime) -> float:
    """How far along a segment's points a moment is, in nautical miles from its start."""
    total = 0.0
    for before, after in zip(points, points[1:], strict=False):
        total += distance_nm((before.latitude, before.longitude), (after.latitude, after.longitude))
        if after.arrived_at == moment:
            break
    return total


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
    tack_gybe_penalty_seconds: int = 0,
    land: LandGrid | None = None,
    depth: DepthGrid | None = None,
    rounding: Sequence[str | None] = (),
    roles: Sequence[str] = (),
    hard_waypoints: Sequence[HardWaypoint] = (),
    strict_depth: bool = False,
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
        tack_gybe_penalty_seconds=tack_gybe_penalty_seconds,
        land=land,
        depth=depth,
        rounding=rounding,
        roles=roles,
        hard_waypoints=hard_waypoints,
        strict_depth=strict_depth,
        conditions_note=conditions_note,
        inventory=inventory,
    ).plan
