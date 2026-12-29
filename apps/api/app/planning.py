"""The plan itself, apart from the routes that serve it (SCRUM-993).

The window a plan is made for, the conditions it samples, the schedule body every plan route
shares, and the small labels a saved plan carries.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from typing import NamedTuple

from fastapi import HTTPException, status
from sqlalchemy.orm import Session
from weather_core.providers.open_meteo import QuotaExceededError

from app import depth_mask, land_mask
from app.boat_tuning import Tuning, resolve_tuning
from app.boat_types import draft_of
from app.config import get_settings
from app.dependencies import (
    boat_or_404,
    conditions_for,
    conditions_note,
    course_for_leg,
    leg_or_404,
    polars_for_boat,
)
from app.evaluate import (
    Conditions,
    DepthPlan,
    DepthPlans,
    Plan,
    SailRule,
    TrackPoint,
    default_rules_for,
    evaluate,
)
from app.geo import distance_nm
from app.limits import PlanLimiter
from app.models import (
    BoatProfile,
    Course,
    Leg,
    PolarSet,
    Run,
)
from app.plan_waypoints import HardWaypoint, expand_marks
from app.polars import (
    PolarTable,
)
from app.route_wind import WindProbe, probe_points
from app.routing import (
    HeldField,
    PlaceField,
    ProbeField,
    SeriesField,
    VectorField,
    route_plan,
    shortest_step_seconds,
)
from app.schemas import (
    ConditionsIn,
    ConditionsSourceIn,
    PlanIn,
)
from app.weather import (
    ConditionsError,
    ConditionsSeries,
    ConditionsService,
    CurrentSample,
    PlaceCurrent,
    WindSample,
    conditions_series,
)
from app.weather_service import current_unavailable_sentence


def pins_course(run: Run, course_id: int) -> bool:
    """Whether a saved run's snapshot names this course: the pins are a copy, not a link."""
    course = run.pins.get("course")
    return isinstance(course, dict) and course.get("id") == course_id


def dimensions(boat: BoatProfile) -> str:
    """A boat's measurements as one line, read from its boat type (SCRUM-1206).

    Dimensions live on the type only; naming only the ones the type actually carries keeps a type
    stored without measurements readable as `no dimensions recorded`.
    """
    hull = boat.boat_type
    parts = [
        f"LOA {hull.loa_m:g} m" if hull is not None and hull.loa_m is not None else "",
        f"beam {hull.beam_m:g} m" if hull is not None and hull.beam_m is not None else "",
        f"draft {hull.draft_m:g} m" if hull is not None and hull.draft_m is not None else "",
    ]
    named = [part for part in parts if part]
    return ", ".join(named) if named else "no dimensions recorded"


def default_plan_name(starts_at: datetime) -> str:
    """A saved plan's name when the crew gave none: the start it was planned from."""
    return f"Plan {starts_at.astimezone(UTC).strftime('%Y-%m-%d %H:%M')} UTC"


class _Planning(NamedTuple):
    """Everything the plan routes need once the inputs have been checked and the table filtered."""

    plan: Plan
    marks: list[tuple[str, float, float]]
    boat: BoatProfile
    leg: Leg
    course: Course
    polars: PolarSet
    # The effective tuning values the plan was computed with: the boat's own with any request
    # override applied (SCRUM-1206).
    tuning: Tuning
    # The reading at the gun and its provenance, whether the caller posted them or the API sampled
    # them (SCRUM-891): the sheet and a saved plan name the numbers the schedule used.
    conditions: ConditionsIn
    source: ConditionsSourceIn | None
    per_leg: bool


# A plan's series must reach the last mark. At two knots a sixty-mile course is thirty hours, so the
# window runs from the start to the end of the course at that floor, never shorter than three hours
# and never longer than the day a forecast is worth asking for. A source that cannot answer the
# window refuses it in its own words, and that refusal is the plan's.
PLAN_MIN_KNOTS = 2.0
PLAN_MIN_HOURS = 3.0
PLAN_MAX_HOURS = 24.0


def plan_window(
    starts_at: datetime, marks: list[tuple[str, float, float]]
) -> tuple[datetime, datetime]:
    """The hours a plan's own fetch covers, sized from the course it walks (SCRUM-891)."""
    distance = sum(
        distance_nm((left[1], left[2]), (right[1], right[2]))
        for left, right in zip(marks, marks[1:], strict=False)
    )
    hours = min(PLAN_MAX_HOURS, max(PLAN_MIN_HOURS, distance / PLAN_MIN_KNOTS + 1.0))
    return starts_at, starts_at + timedelta(hours=hours)


@dataclass(frozen=True)
class ProbeReadings:
    """The wind a plan read around its legs, and how many probes could not answer (SCRUM-1082)."""

    probes: tuple[WindProbe, ...]
    missing: int


def _probe_readings(
    service: ConditionsService,
    marks: list[tuple[str, float, float]],
    at_start: tuple[WindSample, ...],
    start: datetime,
    end: datetime,
    model: str | None,
) -> ProbeReadings:
    """Read the wind at the probes, one series each, before the search walks them (SCRUM-1082).

    The first probe is the start mark, and the report that fetched the plan's conditions already
    answered it: the plan spends four calls a leg rather than five. A probe the source cannot answer
    is counted and left out, because one land cell on a headland must not refuse the crew's course;
    the field's sentence says how many were left out.
    """
    probes: list[WindProbe] = []
    missing = 0
    for index, (latitude, longitude) in enumerate(probe_points(marks)):
        try:
            samples = (
                at_start
                if index == 0
                else service.wind_series(latitude, longitude, start, end, model=model).samples
            )
        except ConditionsError:
            missing += 1
            continue
        probes.append(WindProbe(latitude=latitude, longitude=longitude, samples=samples))
    return ProbeReadings(probes=tuple(probes), missing=missing)


def plan_field(
    conditions: Conditions | ConditionsSeries,
    places: PlaceCurrent | None,
    readings: ProbeReadings | None,
    held: ConditionsIn,
) -> VectorField:
    """The field the routed plan reads: the probes when they answered, else what was posted.

    A plan that fetched its own conditions read them at the probes and at the current stations, so
    both vary by place. A posted series has no probes to read, and holds the series or the typed
    reading, in the words the route's own sentence uses (SCRUM-1082).
    """
    if readings is not None and places is not None and readings.probes:
        return ProbeField(
            probes=readings.probes,
            places=places,
            held=Conditions(
                wind_from_deg=held.wind_from_deg,
                wind_knots=held.wind_knots,
                current_set_deg=held.current_set_deg,
                current_drift_knots=held.current_drift_knots,
            ),
            missing=readings.missing,
        )
    if isinstance(conditions, Conditions):
        return HeldField(conditions)
    if places is not None:
        return PlaceField(conditions, places)
    return SeriesField(conditions)


def sampled_conditions(
    payload: PlanIn,
    marks: list[tuple[str, float, float]],
    service: ConditionsService | None,
    draft_m: float | None = None,
) -> tuple[ConditionsSeries, ConditionsIn, ConditionsSourceIn, PlaceCurrent | None, ProbeReadings]:
    """Read the wind and current the plan walks, when the request carried none (SCRUM-891).

    The window is sized from the course and asked at the first mark, which is where the boat is when
    the clock starts. Every mark travels with the request as a place the current must answer at, so
    one plan fetches the stations near all of them and each leg reads its own pass (SCRUM-958). A
    source that cannot answer raises here, and the route turns it into the 422 or the 503 the
    conditions route gives for the same sentence.

    The wind is then read at the probes around each leg (SCRUM-1082), so the search that follows
    steers on the air ahead and to the side rather than on the gun's reading alone.
    """
    if service is None:
        raise ConditionsError("this API has no weather source, so it cannot read the plan's wind")
    start, end = plan_window(payload.starts_at, marks)
    report = service.report(
        marks[0][1],
        marks[0][2],
        start,
        end,
        "auto",
        model=payload.model,
        points=[(mark[1], mark[2]) for mark in marks],
        draft_m=draft_m,
    )
    series = conditions_series(
        [
            WindSample(at=sample.at, from_deg=sample.from_deg, knots=sample.knots)
            for sample in report.wind.samples
        ],
        [
            CurrentSample(at=sample.at, set_deg=sample.set_deg, drift_knots=sample.drift_knots)
            for sample in report.current.samples
        ],
    )
    wind = report.wind.samples[0]
    current = report.current.samples[0]
    reading = ConditionsIn(
        wind_from_deg=wind.from_deg,
        wind_knots=wind.knots,
        current_set_deg=current.set_deg,
        current_drift_knots=current.drift_knots,
    )
    provenance = report.wind.provenance
    source = ConditionsSourceIn(
        source=provenance.source,
        mode=provenance.mode,
        retrieved_at=provenance.retrieved_at,
        # The series' own data date travels with the plan (SCRUM-1106); a source that publishes
        # none leaves it unset, and the plan's note says so.
        model_run_at=provenance.model_run_at,
        resolution_km=provenance.resolution_km,
        detail=f"{provenance.detail}; current from {', '.join(report.current.stations)}",
        model=payload.model,
    )
    readings = _probe_readings(service, marks, report.wind.samples, start, end, payload.model)
    return series, reading, source, report.current.places, readings


# The sentence the plan shows when an alternate plan beats the baseline (SCRUM-1419).
ALTERNATE_SOONER = (
    "The course could be finished {sooner} sooner, but the track touches areas not covered by "
    "existing reference data."
)


def _plan_track(plan: Plan, marks: Sequence[tuple[str, float, float]]) -> tuple[TrackPoint, ...]:
    """The plan's whole track: the routed points, or the chords a walked plan crossed."""
    track: list[TrackPoint] = []
    for index, leg in enumerate(plan.legs):
        if leg.points:
            track.extend(
                TrackPoint(
                    latitude=point.latitude,
                    longitude=point.longitude,
                    arrived_at=point.arrived_at,
                    heading_deg=point.heading_deg,
                    twa_deg=point.twa_deg,
                )
                for point in leg.points
            )
        elif index + 1 < len(marks):
            track.append(TrackPoint(marks[index][1], marks[index][2], leg.started_at))
            track.append(TrackPoint(marks[index + 1][1], marks[index + 1][2], leg.arrived_at))
    return tuple(track)


def _depth_plan(
    plan: Plan,
    marks: Sequence[tuple[str, float, float]],
    *,
    message: str | None = None,
    warning: bool = False,
) -> DepthPlan:
    """One depth plan from a solved plan: its elapsed time, its track, its message and its flag."""
    return DepthPlan(
        elapsed_seconds=plan.duration_seconds,
        track=_plan_track(plan, marks),
        message=message,
        warning=warning,
    )


# The depth sentence the no-current warning adds when the course is outside every depth box
# (SCRUM-1368). Inside a box the depth is checked, so the sentence is left off.
NO_DEPTH_SENTENCE = (
    "Water depth data is not available for this area, so shallow water is not warned."
)


def course_in_depth_box(
    marks: Sequence[tuple[str, float, float]], depth: depth_mask.Coverage | None
) -> bool:
    """Whether any sampled point of the course chords lies inside a recorded depth box."""
    if depth is None:
        return False
    for start, end in zip(marks, marks[1:], strict=False):
        length = distance_nm((start[1], start[2]), (end[1], end[2]))
        steps = max(1, math.ceil(length / 0.25))
        for step in range(steps + 1):
            latitude = start[1] + (end[1] - start[1]) * step / steps
            longitude = start[2] + (end[2] - start[2]) * step / steps
            if depth.covers(latitude, longitude):
                return True
    return False


def no_current_warning(
    marks: Sequence[tuple[str, float, float]], depth: depth_mask.Coverage | None
) -> str:
    """The warning for a plan that runs with zero drift (SCRUM-1368).

    Inside a depth box the depth is checked, so the depth sentence is left off; outside every box
    the warning adds it.
    """
    warning = current_unavailable_sentence()
    if not course_in_depth_box(marks, depth):
        warning = f"{warning} {NO_DEPTH_SENTENCE}"
    return warning


def _chords_touch_unknown(
    marks: Sequence[tuple[str, float, float]], depth: depth_mask.DepthGrid
) -> bool:
    """Whether a straight leg between the constraints crosses water with no recorded depth.

    A cheap guard before the extra alternate solve (SCRUM-1419): when the straight course stays in
    known water, no unknown-depth route can beat the baseline that already goes straight.
    """
    for start, end in zip(marks, marks[1:], strict=False):
        length = distance_nm((start[1], start[2]), (end[1], end[2]))
        steps = max(1, math.ceil(length / 0.25))
        for step in range(steps + 1):
            latitude = start[1] + (end[1] - start[1]) * step / steps
            longitude = start[2] + (end[2] - start[2]) * step / steps
            if not depth.covers(latitude, longitude) or depth.shallow(latitude, longitude) is None:
                return True
    return False


def _sooner(minutes: int) -> str:
    """Minutes saved as HH:MM, the way the message names it."""
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def _routed_depth_plans(
    marks: Sequence[tuple[str, float, float]],
    solve: Callable[[bool], Plan],
    depth: depth_mask.DepthGrid | None,
) -> tuple[Plan, DepthPlans]:
    """The routed plan shown and its two depth plans (SCRUM-1419).

    The baseline is solved in known-depth water only and is shown by default. The alternate plan
    may cross unknown depth and is solved only when a straight leg touches it; when it is at least
    a minute faster it is kept with the owner's message and the warning flag. When the baseline
    does not exist the alternate is the only plan shown, with the warning; when neither exists the
    baseline's refusal is raised.
    """
    failure: ValueError | None = None
    baseline: Plan | None
    try:
        baseline = solve(True)
    except ValueError as error:
        baseline, failure = None, error
    alternate: DepthPlan | None = None
    if depth is not None and _chords_touch_unknown(marks, depth):
        try:
            candidate: Plan | None = solve(False)
        except ValueError:
            candidate = None
        if candidate is not None:
            if baseline is None:
                return candidate, DepthPlans(
                    alternate=_depth_plan(candidate, marks, warning=True), shown="alternate"
                )
            minutes = round((baseline.duration_seconds - candidate.duration_seconds) / 60)
            if minutes >= 1:
                alternate = _depth_plan(
                    candidate,
                    marks,
                    message=ALTERNATE_SOONER.format(sooner=_sooner(minutes)),
                    warning=True,
                )
    if baseline is None:
        if failure is None:  # pragma: no cover - solve raised without a ValueError
            raise ValueError("the baseline plan could not be solved")
        raise failure
    return baseline, DepthPlans(
        baseline=_depth_plan(baseline, marks), alternate=alternate, shown="baseline"
    )


def _walked_depth_plans(
    marks: Sequence[tuple[str, float, float]],
    solve: Callable[[bool], Plan],
    depth: depth_mask.DepthGrid | None,
) -> tuple[Plan, DepthPlans]:
    """The walked plan shown and its depth plans (SCRUM-1419).

    A walk cannot take a different line, so the alternate only matters when the strict walk has a
    gap from unknown depth and the looser walk has none: then the alternate is the only plan shown,
    with the warning. A gap the water keeps in both plans leaves the plan with no depth plans, as
    before.
    """
    plan = solve(True)
    if not plan.gaps and plan.legs:
        return plan, DepthPlans(baseline=_depth_plan(plan, marks), shown="baseline")
    candidate = solve(False) if depth is not None and plan.gaps and plan.legs else None
    if candidate is not None and not candidate.gaps:
        return candidate, DepthPlans(
            alternate=_depth_plan(candidate, marks, warning=True), shown="alternate"
        )
    return plan, DepthPlans()


def plan_for(
    session: Session,
    leg_id: int,
    payload: PlanIn,
    limiter: PlanLimiter,
    service: ConditionsService | None = None,
) -> _Planning:
    """Check ownership, filter the crossover table, evaluate — the one path all three routes use.

    The JSON plan, the GPX, the CSV and the PDF call this, so a 404, a 409, a refused sail or a
    warning cannot differ between what a reader sees on screen and what they print or load into a
    plotter.
    """
    leg = leg_or_404(session, leg_id)
    boat = boat_or_404(session, payload.boat_id)
    polars = polars_for_boat(session, payload.polar_set_id, boat)
    course = course_for_leg(session, payload.course_id, leg)
    # The job size is checked here, where every plan and every export passes: a course larger
    # than `PLAN_MAX_MARKS` is refused with its count rather than searched (SCRUM-606).
    refusal = limiter.job_size_refusal(len(course.marks))
    if refusal is not None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, refusal)
    if course.kind != "verified":
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"course {course.id} is {course.kind}, not confirmed; place its marks on the map and "
            "confirm it before planning",
        )
    table = PolarTable.from_points(
        (point.twa_deg, point.tws_knots, point.speed_knots) for point in polars.points
    )
    supplied = (
        tuple(SailRule(**rule.model_dump()) for rule in payload.crossover)
        if payload.crossover
        else None
    )
    marks = [(mark.name, mark.latitude, mark.longitude) for mark in course.marks]
    posted = payload.conditions_series
    conditions: Conditions | ConditionsSeries
    reading: ConditionsIn
    source: ConditionsSourceIn | None
    # The current as a field, when this plan fetched its own conditions (SCRUM-958), and the wind
    # read at the probes around each leg (SCRUM-1082).
    places: PlaceCurrent | None = None
    readings: ProbeReadings | None = None
    per_leg: bool
    # The draft the depth grids are read against comes from the boat type (SCRUM-1206).
    draft_m = draft_of(session, boat)
    try:
        tuning = resolve_tuning(
            boat,
            adjustment_factor=payload.adjustment_factor,
            change_margin=payload.change_margin,
            sail_change_penalty_seconds=payload.sail_change_penalty_seconds,
            tack_gybe_penalty_seconds=payload.tack_gybe_penalty_seconds,
        )
        if payload.conditions is None and posted is None:
            # No wind travelled with the request (SCRUM-891): the API reads the series itself, so
            # the screen, the GPX, the CSV and the sheet all walk the hours one source answered.
            # The current comes back as a field too, so each mark reads its own pass (SCRUM-958).
            conditions, reading, source, places, readings = sampled_conditions(
                payload, marks, service, draft_m
            )
            per_leg = True
        else:
            if payload.conditions is None:
                raise ValueError("a conditions series needs the reading at the start with it")
            # A posted series is walked leg by leg; without one the plan holds the start reading.
            conditions = conditions_for(payload.conditions, posted)
            reading = payload.conditions
            source = payload.conditions_source
            per_leg = posted is not None
        # No plan is refused for a sail the boat does not carry (SCRUM-976). The table the caller
        # wrote down is taken as written and the class default is taken whole; the inventory says
        # which sails the boat has, and a leg that flies one it lacks says so in its warnings.
        sails_on_board = [sail.name for sail in boat.sails]
        rules = supplied if supplied is not None else default_rules_for(sails_on_board)
        note = conditions_note(source, per_leg)
        hard_waypoints = tuple(
            HardWaypoint(id=waypoint.id, latitude=waypoint.latitude, longitude=waypoint.longitude)
            for waypoint in payload.hard_waypoints or ()
        )
        # The grids both plans read: the land grid, and the recorded depth with this boat's draft
        # applied (SCRUM-845). A boat with no draft on file gets no depth grid, and the plan says
        # depth was not checked.
        land = land_mask.load(get_settings().land_mask_file)
        grid = depth_mask.load_all(
            get_settings().depth_mask_file,
            get_settings().depth_overlay_dir,
            draft_m=draft_m,
        )
        stops = expand_marks(marks, hard_waypoints)
        sides = tuple(mark.rounding if mark.role == "round" else None for mark in course.marks)
        roles = tuple(mark.role for mark in course.marks)

        def solve(strict: bool) -> Plan:
            """One routed solve: known-depth water only when `strict` (SCRUM-1419)."""
            # The routed plan is the same `Plan` the fixed track is: the exports that take a plan
            # take this one unchanged, with the line the router found in each leg's points. The
            # walk's 5 s step is finer than the router's grid, and a step that short cannot leave
            # a cell, so the route gets the shortest step its grid can record (SCRUM-925). That
            # is a floor only: `route_course` lifts each leg's step to the speed that leg is
            # sailed at (SCRUM-1080).
            step = max(payload.step_seconds, shortest_step_seconds(table))
            return route_plan(
                marks,
                table,
                plan_field(conditions, places, readings, reading),
                rules,
                starts_at=payload.starts_at,
                step_seconds=step,
                change_margin=tuning.change_margin,
                adjustment_factor=tuning.adjustment_factor,
                sail_change_penalty_seconds=tuning.sail_change_penalty_seconds,
                tack_gybe_penalty_seconds=tuning.tack_gybe_penalty_seconds,
                land=land,
                depth=grid,
                # The sides the course states, mark by mark: a round mark the SI names a side
                # for is rounded, not crossed, so the plan's line is one the route check can
                # pass (SCRUM-759). A start, finish or log mark is never rounded (SCRUM-1418).
                rounding=sides,
                roles=roles,
                hard_waypoints=hard_waypoints,
                strict_depth=strict,
                course_kind=course.kind,
                conditions_note=note,
                inventory=sails_on_board,
            )

        def walk(strict: bool) -> Plan:
            """The internal straight-line fallback, when the router cannot find a route."""
            return evaluate(
                marks,
                table,
                conditions,
                rules,
                starts_at=payload.starts_at,
                step_seconds=payload.step_seconds,
                change_margin=tuning.change_margin,
                adjustment_factor=tuning.adjustment_factor,
                sail_change_penalty_seconds=tuning.sail_change_penalty_seconds,
                course_kind=course.kind,
                conditions_note=note,
                inventory=sails_on_board,
                # The water the walk crosses is read from the same grids the route check reads
                # (SCRUM-1107): a leg over land or over water shallower than the boat needs is a
                # gap with its reason, not a schedule that quietly sails it.
                land=land,
                depth=grid,
                hard_waypoints=hard_waypoints,
                strict_depth=strict,
            )

        try:
            plan, depth_plans = _routed_depth_plans(stops, solve, grid)
        except ValueError as error:
            # A straight line is internal only (SCRUM-1465): the router could not find a route
            # over the water, so the plan falls back to the chords and every leg says so.
            plan, depth_plans = _walked_depth_plans(stops, walk, grid)
            fallback = (
                "The plan uses straight lines between the marks because the router could not "
                f"find a route over the water: {error}"
            )
            plan = replace(
                plan,
                warnings=(fallback, *plan.warnings),
                legs=tuple(
                    replace(leg, warnings=(fallback, *leg.warnings)) for leg in plan.legs
                ),
            )
        plan = replace(plan, depth_plans=depth_plans)
        # SCRUM-1368: a fetched plan with no current station covering the course runs with zero
        # drift and carries the warning; the depth sentence appears only outside the depth boxes.
        current_missing = places is not None and (
            not places.places
            or any(places.at(lat, lon, payload.starts_at) is None for _, lat, lon in marks)
        )
        if current_missing:
            plan = replace(plan, warnings=(no_current_warning(marks, grid), *plan.warnings))
    except QuotaExceededError as error:
        # A spent upstream quota is a named 503, as the conditions route gives it.
        reset = f"; it resets at {error.reset_at.isoformat()}" if error.reset_at else ""
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            f"Open-Meteo request limit reached{reset}",
        ) from error
    except ValueError as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)) from error
    return _Planning(
        plan=plan,
        marks=marks,
        boat=boat,
        leg=leg,
        course=course,
        polars=polars,
        tuning=tuning,
        conditions=reading,
        source=source,
        per_leg=per_leg,
    )
