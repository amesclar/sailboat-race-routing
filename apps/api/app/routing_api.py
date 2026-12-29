"""`POST /v1/legs/{leg_id}/routes`: the isochrone route, saved as the run it was found in.

A route is not a plan. `POST /v1/legs/{leg_id}/plans` walks the posted course mark to mark with a
sail per leg; this answers where a boat would sail between the first and the last mark of a
confirmed course, and stores that answer as a run (SCRUM-600) so the inputs and the result stay
together and reproduce.

It is also not a legality check. Whether the line crosses a shoal, rounds a mark on the wrong side
or cuts a restricted area is SCRUM-605's validation route, on the route this one returns: a route
that is fast and a route that is allowed are two different questions.

A course with marks between the first and the last is walked through every one of them, each leg
solved from the arrival of the leg before it and given one sail from the crossover table with the
change penalty (SCRUM-644). The legs carry the `M01..Mnn` labels the plan's GPX and CSV use, so the
map, the file and the schedule name a mark the same way.

The run's `pins` carry the inputs as numbers beside the answer — the start moment, the wind and
current vector, the search settings, and a posted series hour by hour with its provenance — so the
same route can be planned again from the saved run, rather than from a forecast that has moved
since.
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, status

from app import depth_mask, land_mask
from app.boat_tuning import Tuning, resolve_tuning
from app.boat_types import draft_of
from app.config import get_settings
from app.dependencies import (
    SessionDep,
    boat_or_404,
    conditions_for,
    conditions_note,
    course_for_leg,
    leg_or_404,
    polars_for_boat,
)
from app.evaluate import Conditions, DepthPlan, DepthPlans, TrackPoint, default_rules_for
from app.exports import format_time
from app.models import Run, snapshot
from app.plan_waypoints import HardWaypoint
from app.polars import PolarTable
from app.routing import HeldField, RoutedCourse, SeriesField, route_course
from app.schemas import RouteIn, RouteLegOut, RouteOut, RoutePointOut, RouteRunOut
from app.stored import depth_plans_document, waypoints_document

router = APIRouter(prefix="/v1", tags=["routing"])


def _route_out(result: RoutedCourse) -> RouteOut:
    """The engine's answer as the contract's answer: a leg per mark pair, with its own points."""
    return RouteOut(
        course_kind=result.course_kind,
        field=result.field,
        legs=[
            RouteLegOut(
                index=leg.index,
                from_waypoint=leg.from_waypoint,
                to_waypoint=leg.to_waypoint,
                sail=leg.sail,
                started_at=leg.started_at,
                arrived_at=leg.arrived_at,
                distance_nm=leg.distance_nm,
                duration_seconds=leg.duration_seconds,
                points=[RoutePointOut.model_validate(point) for point in leg.points],
                warnings=list(leg.warnings),
            )
            for leg in result.legs
        ],
        distance_nm=result.distance_nm,
        duration_seconds=result.duration_seconds,
        arrived_at=result.arrived_at,
        steps=result.steps,
        candidates=result.candidates,
        refused=result.refused,
        warnings=list(result.warnings),
    )


def _route_pins(result: RoutedCourse, inputs: dict[str, object]) -> dict[str, object]:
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
        "roundings": [
            {
                "name": rounding.name,
                "side": rounding.side,
                "latitude": rounding.latitude,
                "longitude": rounding.longitude,
            }
            for rounding in result.roundings
        ],
        "legs": [
            {
                "index": leg.index,
                "from_waypoint": leg.from_waypoint,
                "to_waypoint": leg.to_waypoint,
                "sail": leg.sail,
                "started_at": format_time(leg.started_at),
                "arrived_at": format_time(leg.arrived_at),
                "distance_nm": leg.distance_nm,
                "duration_seconds": leg.duration_seconds,
                "steps": leg.steps,
                "candidates": leg.candidates,
                "refused": leg.refused,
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
                    for point in leg.points
                ],
                "warnings": list(leg.warnings),
            }
            for leg in result.legs
        ],
        "warnings": list(result.warnings),
        # The waypoints and the depth plans a run stores, in the same shape as a saved plan's
        # (SCRUM-1420). T2 (SCRUM-1418) fills the waypoints; T3 (SCRUM-1419) adds the alternate.
        "waypoints": waypoints_document(result.plan.waypoints),
        "depth_plans": depth_plans_document(
            DepthPlans(
                baseline=DepthPlan(
                    elapsed_seconds=result.duration_seconds,
                    track=tuple(
                        TrackPoint(
                            latitude=point.latitude,
                            longitude=point.longitude,
                            arrived_at=point.arrived_at,
                            heading_deg=point.heading_deg,
                            twa_deg=point.twa_deg,
                        )
                        for leg in result.legs
                        for point in leg.points
                    ),
                ),
                alternate=None,
                shown="baseline",
            )
        ),
    }


def _route_inputs(payload: RouteIn, tuning: Tuning) -> dict[str, object]:
    """The numbers a route was searched with, so the saved run can be planned again as it was.

    The result describes what the search found; this is what it was given. A posted series is
    pinned hour by hour rather than by its provenance alone, because fetching it again for a replay
    would answer from a forecast that has moved since the run was saved. The tuning block is the
    effective set: the boat's own values with any request override applied (SCRUM-1206).
    """
    inputs: dict[str, object] = {
        "starts_at": format_time(payload.starts_at),
        "conditions": payload.conditions.model_dump(mode="json"),
        "step_seconds": payload.step_seconds,
        "heading_step_deg": payload.heading_step_deg,
        "max_turn_deg": payload.max_turn_deg,
        "cell_nm": payload.cell_nm,
        "max_steps": payload.max_steps,
        "change_margin": tuning.change_margin,
        "tuning": tuning.as_dict(),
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
    if payload.hard_waypoints is not None:
        inputs["hard_waypoints"] = [
            waypoint.model_dump(mode="json") for waypoint in payload.hard_waypoints
        ]
    return inputs


@router.post(
    "/legs/{leg_id}/routes",
    response_model=RouteRunOut,
    status_code=status.HTTP_201_CREATED,
)
def route_leg(leg_id: int, payload: RouteIn, session: SessionDep) -> RouteRunOut:
    """Route a confirmed course mark to mark, and save the answer as a run.

    Every refusal is the one the plan routes give, in the same words: an unknown leg, a boat or
    polar set this leg's boat does not own, a course that belongs to another leg, or a course the
    crew has not confirmed. A route on an unconfirmed course would place a line on marks nobody
    checked, and a leg with no sail in the boat's inventory is refused rather than given one it
    does not carry (SCRUM-632).
    """
    leg = leg_or_404(session, leg_id)
    boat = boat_or_404(session, payload.boat_id)
    polars = polars_for_boat(session, payload.polar_set_id, boat)
    course = course_for_leg(session, payload.course_id, leg)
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
    block = conditions_for(payload.conditions, posted)
    field = HeldField(block) if isinstance(block, Conditions) else SeriesField(block)
    draft_m = draft_of(session, boat)
    try:
        tuning = resolve_tuning(
            boat,
            adjustment_factor=payload.adjustment_factor,
            change_margin=payload.change_margin,
            sail_change_penalty_seconds=payload.sail_change_penalty_seconds,
            tack_gybe_penalty_seconds=payload.tack_gybe_penalty_seconds,
        )
        # The class table goes in whole and the inventory beside it (SCRUM-976): a leg the boat
        # has no sail for flies the nearest one it carries and says which the conditions wanted,
        # rather than refusing the route.
        sails_on_board = [sail.name for sail in boat.sails]
        rules = default_rules_for(sails_on_board)
        result = route_course(
            marks,
            table,
            field,
            rules,
            starts_at=payload.starts_at,
            step_seconds=payload.step_seconds,
            heading_step_deg=payload.heading_step_deg,
            max_turn_deg=payload.max_turn_deg,
            cell_nm=payload.cell_nm,
            max_steps=payload.max_steps,
            change_margin=tuning.change_margin,
            adjustment_factor=tuning.adjustment_factor,
            sail_change_penalty_seconds=tuning.sail_change_penalty_seconds,
            tack_gybe_penalty_seconds=tuning.tack_gybe_penalty_seconds,
            # The grid that ships with the image, so a leg goes round a headland; unreadable, the
            # route says land was not checked instead of claiming clear water.
            land=land_mask.load(get_settings().land_mask_file),
            # The recorded depth grid with this boat's draft applied; no draft on file means the
            # route says depth was not checked rather than guessing one (SCRUM-845).
            depth=depth_mask.load_all(
                get_settings().depth_mask_file,
                get_settings().depth_overlay_dir,
                draft_m=draft_m,
            ),
            # The sides the course states, mark by mark: a mark the SI names a side for is rounded,
            # not crossed, so the line is one the route check can pass (SCRUM-759).
            rounding=tuple(
                mark.rounding if mark.role == "round" else None for mark in course.marks
            ),
            roles=tuple(mark.role for mark in course.marks),
            hard_waypoints=tuple(
                HardWaypoint(
                    id=waypoint.id, latitude=waypoint.latitude, longitude=waypoint.longitude
                )
                for waypoint in payload.hard_waypoints or ()
            ),
            course_kind=course.kind,
            conditions_note=conditions_note(payload.conditions_source, posted is not None),
            inventory=sails_on_board,
        )
    except ValueError as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)) from error

    name = (payload.name or "").strip() or f"Route {marks[0][0]} to {marks[-1][0]}"
    run = Run(
        name=name,
        leg=leg,
        pins={
            **snapshot(boat=boat, polars=polars, course=course, tuning=tuning.as_dict()),
            "route": _route_pins(result, _route_inputs(payload, tuning)),
        },
    )
    session.add(run)
    session.commit()
    session.refresh(run)
    return RouteRunOut(run_id=run.id, route=_route_out(result))
