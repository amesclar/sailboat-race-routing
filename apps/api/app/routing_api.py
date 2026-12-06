"""`POST /v1/legs/{leg_id}/routes`: the isochrone route, saved as the run it was found in.

A route is not a plan. `POST /v1/legs/{leg_id}/plans` walks the posted course mark to mark with a
sail per leg; this answers where a boat would sail between the first and the last mark of a
confirmed course, and stores that answer as a run (SCRUM-600) so the inputs and the result stay
together and reproduce.

It is also not a legality check. Whether the line crosses a shoal, rounds a mark on the wrong side
or cuts a restricted area is SCRUM-605's validation route, on the route this one returns: a route
that is fast and a route that is allowed are two different questions.

A course with marks between the first and the last gets a warning naming them, because this does not
visit them: solving a leg through every mark in order is SCRUM-644.

The run's `pins` carry the inputs as numbers beside the answer — the start moment, the wind and
current vector, the search settings, and a posted series hour by hour with its provenance — so the
same route can be planned again from the saved run, rather than from a forecast that has moved
since.
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, status

from app.api import (
    SessionDep,
    _boat,
    _conditions_for,
    _conditions_note,
    _course_for,
    _leg,
    _polars_for,
)
from app.evaluate import Conditions
from app.exports import format_time
from app.models import Run, snapshot
from app.polars import PolarTable
from app.routing import HeldField, Route, SeriesField, route
from app.schemas import RouteIn, RouteOut, RoutePointOut, RouteRunOut

router = APIRouter(prefix="/v1", tags=["routing"])


def _route_out(result: Route, *, warnings: list[str]) -> RouteOut:
    """The engine's answer as the contract's answer, with the warnings the route carries."""
    return RouteOut(
        course_kind=result.course_kind,
        field=result.field,
        points=[RoutePointOut.model_validate(point) for point in result.points],
        distance_nm=result.distance_nm,
        duration_seconds=result.duration_seconds,
        arrived_at=result.arrived_at,
        steps=result.steps,
        candidates=result.candidates,
        refused=result.refused,
        warnings=warnings,
    )


def _route_pins(result: Route, inputs: dict[str, object]) -> dict[str, object]:
    """What a saved route is reproducible from: the inputs, the grid and the path itself.

    Times go out through `format_time`, the same formatter the GPX and the CSV use, so a run read
    back cannot disagree with the file printed from it about when a point was reached.
    """
    return {
        "inputs": inputs,
        "field": result.field,
        "steps": result.steps,
        "candidates": result.candidates,
        "refused": result.refused,
        "distance_nm": result.distance_nm,
        "duration_seconds": result.duration_seconds,
        "arrived_at": format_time(result.arrived_at),
        "points": [
            {
                "index": point.index,
                "latitude": point.latitude,
                "longitude": point.longitude,
                "arrived_at": format_time(point.arrived_at),
                "heading_deg": point.heading_deg,
                "twa_deg": point.twa_deg,
                "tws_knots": point.tws_knots,
                "wind_from_deg": point.wind_from_deg,
                "boat_speed_knots": point.boat_speed_knots,
                "ground_speed_knots": point.ground_speed_knots,
                "outside_range": point.outside_range,
            }
            for point in result.points
        ],
        "warnings": list(result.warnings),
    }


def _route_inputs(payload: RouteIn) -> dict[str, object]:
    """The numbers a route was searched with, so the saved run can be planned again as it was.

    The result describes what the search found; this is what it was given. A posted series is
    pinned hour by hour rather than by its provenance alone, because fetching it again for a replay
    would answer from a forecast that has moved since the run was saved.
    """
    inputs: dict[str, object] = {
        "starts_at": format_time(payload.starts_at),
        "conditions": payload.conditions.model_dump(mode="json"),
        "step_seconds": payload.step_seconds,
        "heading_step_deg": payload.heading_step_deg,
        "max_turn_deg": payload.max_turn_deg,
        "cell_nm": payload.cell_nm,
        "max_steps": payload.max_steps,
    }
    if payload.conditions_series is not None:
        inputs["conditions_series"] = {
            "wind": [
                {"at": format_time(sample.at), "from_deg": sample.from_deg, "knots": sample.knots}
                for sample in payload.conditions_series.wind
            ],
            "current": [
                {
                    "at": format_time(sample.at),
                    "set_deg": sample.set_deg,
                    "drift_knots": sample.drift_knots,
                }
                for sample in payload.conditions_series.current
            ],
        }
    if payload.conditions_source is not None:
        inputs["conditions_source"] = payload.conditions_source.model_dump(mode="json")
    return inputs


@router.post(
    "/legs/{leg_id}/routes",
    response_model=RouteRunOut,
    status_code=status.HTTP_201_CREATED,
)
def route_leg(leg_id: int, payload: RouteIn, session: SessionDep) -> RouteRunOut:
    """Route between the first and last mark of a confirmed course, and save the answer as a run.

    Every refusal is the one the plan routes give, in the same words: an unknown leg, a boat or
    polar set this leg's boat does not own, a course that belongs to another leg, or a course the
    crew has not confirmed. A route on an unconfirmed course would place a line on marks nobody
    checked.
    """
    leg = _leg(session, leg_id)
    boat = _boat(session, payload.boat_id)
    polars = _polars_for(session, payload.polar_set_id, boat)
    course = _course_for(session, payload.course_id, leg)
    if course.kind != "verified":
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"course {course.id} is {course.kind}, not confirmed; place its marks on the map and "
            "confirm it before routing",
        )
    marks = [(mark.name, mark.latitude, mark.longitude) for mark in course.marks]
    if len(marks) < 2:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            f"course {course.id} has {len(marks)} mark(s); a route needs a start and a finish",
        )
    table = PolarTable.from_points(
        (point.twa_deg, point.tws_knots, point.speed_knots) for point in polars.points
    )
    posted = payload.conditions_series
    block = _conditions_for(payload.conditions, posted)
    field = HeldField(block) if isinstance(block, Conditions) else SeriesField(block)
    try:
        result = route(
            marks[0],
            marks[-1],
            table,
            field,
            starts_at=payload.starts_at,
            step_seconds=payload.step_seconds,
            heading_step_deg=payload.heading_step_deg,
            max_turn_deg=payload.max_turn_deg,
            cell_nm=payload.cell_nm,
            max_steps=payload.max_steps,
            course_kind=course.kind,
            conditions_note=_conditions_note(payload.conditions_source, posted is not None),
        )
    except ValueError as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)) from error

    warnings = list(result.warnings)
    if len(marks) > 2:
        between = ", ".join(f"'{name}'" for name, _, _ in marks[1:-1])
        warnings.append(
            f"the route runs from '{marks[0][0]}' to '{marks[-1][0]}' and does not visit "
            f"{between}; solving a leg through every mark in order is SCRUM-644"
        )
    name = (payload.name or "").strip() or f"Route {marks[0][0]} to {marks[-1][0]}"
    run = Run(
        name=name,
        leg=leg,
        pins={
            **snapshot(boat=boat, polars=polars, course=course),
            "route": _route_pins(result, _route_inputs(payload)),
        },
    )
    session.add(run)
    session.commit()
    session.refresh(run)
    return RouteRunOut(run_id=run.id, route=_route_out(result, warnings=warnings))
