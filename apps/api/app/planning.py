"""The plan itself, apart from the routes that serve it (SCRUM-993).

The window a plan is made for, the conditions it samples, the schedule body every plan route
shares, and the small labels a saved plan carries.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import NamedTuple

from fastapi import HTTPException, status
from sqlalchemy.orm import Session
from weather_core.providers.open_meteo import QuotaExceededError

from app import depth_mask, land_mask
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
    Plan,
    SailRule,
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
from app.polars import (
    PolarTable,
)
from app.routing import HeldField, PlaceField, SeriesField, route_plan, shortest_step_seconds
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


def pins_course(run: Run, course_id: int) -> bool:
    """Whether a saved run's snapshot names this course: the pins are a copy, not a link."""
    course = run.pins.get("course")
    return isinstance(course, dict) and course.get("id") == course_id


def dimensions(boat: BoatProfile) -> str:
    """A boat's measurements as one line, naming only the ones the profile actually carries."""
    parts = [
        f"LOA {boat.loa_m:g} m" if boat.loa_m is not None else "",
        f"beam {boat.beam_m:g} m" if boat.beam_m is not None else "",
        f"draft {boat.draft_m:g} m" if boat.draft_m is not None else "",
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


def sampled_conditions(
    payload: PlanIn,
    marks: list[tuple[str, float, float]],
    service: ConditionsService | None,
    draft_m: float | None = None,
) -> tuple[ConditionsSeries, ConditionsIn, ConditionsSourceIn, PlaceCurrent | None]:
    """Read the wind and current the plan walks, when the request carried none (SCRUM-891).

    The window is sized from the course and asked at the first mark, which is where the boat is when
    the clock starts. Every mark travels with the request as a place the current must answer at, so
    one plan fetches the stations near all of them and each leg reads its own pass (SCRUM-958). A
    source that cannot answer raises here, and the route turns it into the 422 or the 503 the
    conditions route gives for the same sentence.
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
        resolution_km=provenance.resolution_km,
        detail=f"{provenance.detail}; current from {', '.join(report.current.stations)}",
        model=payload.model,
    )
    return series, reading, source, report.current.places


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
    # The current as a field, when this plan fetched its own conditions (SCRUM-958).
    places: PlaceCurrent | None = None
    per_leg: bool
    try:
        if payload.conditions is None and posted is None:
            # No wind travelled with the request (SCRUM-891): the API reads the series itself, so
            # the screen, the GPX, the CSV and the sheet all walk the hours one source answered.
            # The current comes back as a field too, so each mark reads its own pass (SCRUM-958).
            conditions, reading, source, places = sampled_conditions(
                payload, marks, service, boat.draft_m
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
        if payload.route:
            # The routed plan is the same `Plan` the fixed track is: the exports that take a
            # plan take this one unchanged, with the line the router found in each leg's points.
            # The walk's 5 s step is finer than the router's grid, and a step that short cannot
            # leave a cell, so the route gets the shortest step its grid can record (SCRUM-925).
            # That is a floor only: `route_course` lifts each leg's step to the speed that leg is
            # sailed at, because a slow leg stepped at the polar's fastest-cell rate cannot move
            # the search at all (SCRUM-1080).
            step = max(payload.step_seconds, shortest_step_seconds(table))
            plan = route_plan(
                marks,
                table,
                HeldField(conditions)
                if isinstance(conditions, Conditions)
                else PlaceField(conditions, places)
                if places is not None
                else SeriesField(conditions),
                rules,
                starts_at=payload.starts_at,
                step_seconds=step,
                change_margin=payload.change_margin,
                # The grid that ships with the image, so a plan goes round a headland; unreadable,
                # the route says land was not checked instead of claiming clear water.
                land=land_mask.load(get_settings().land_mask_file),
                # The recorded depth grid with this boat's draft applied; a boat with no draft on
                # file gets no grid, and the route says depth was not checked (SCRUM-845).
                depth=depth_mask.load_all(
                    get_settings().depth_mask_file,
                    get_settings().depth_overlay_dir,
                    draft_m=boat.draft_m,
                ),
                # The sides the course states, mark by mark: a mark the SI names a side for is
                # rounded, not crossed, so the plan's line is one the route check can pass
                # (SCRUM-759).
                rounding=tuple(mark.rounding for mark in course.marks),
                course_kind=course.kind,
                conditions_note=note,
                inventory=sails_on_board,
            )
        else:
            plan = evaluate(
                marks,
                table,
                conditions,
                rules,
                starts_at=payload.starts_at,
                step_seconds=payload.step_seconds,
                change_margin=payload.change_margin,
                course_kind=course.kind,
                conditions_note=note,
                inventory=sails_on_board,
            )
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
        conditions=reading,
        source=source,
        per_leg=per_leg,
    )
