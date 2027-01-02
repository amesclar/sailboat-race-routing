"""Plans, the saved plan and the exports (SCRUM-993)."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, HTTPException, Request, Response, status

from app.boat_tuning import tuning_from_inputs
from app.dependencies import SessionDep, leg_or_404, saved_plan_or_404
from app.evaluate import (
    GAP_SENTENCE,
    Plan,
)
from app.exports import Mark, csv_document, gpx_document, plan_export_payload, polar_line
from app.gpxcheck import check_gpx
from app.models import (
    Course,
    SavedPlan,
    snapshot,
)
from app.pdf import PlanSource, pdf_document
from app.planning import default_plan_name, dimensions, plan_for
from app.planning_model import PLANNING_MODEL_VERSION
from app.schemas import (
    PlanIn,
    PlanOut,
    SavedPlanIn,
    SavedPlanOut,
    SavedPlanPatch,
    SavedPlanSummaryOut,
)
from app.stored import (
    mark_rows,
    plan_document,
    plan_from_document,
    sheet_source,
    summary,
)

router = APIRouter()


def _marks_for_course(course: Course) -> list[Mark]:
    """The course's marks with their role and side, as the exports read them (SCRUM-1424)."""
    return [
        (mark.name, mark.latitude, mark.longitude, mark.rounding, mark.role)
        for mark in course.marks
    ]


def _marks_from_inputs(inputs: dict[str, Any]) -> list[Mark]:
    """A saved plan's frozen marks, keeping a role saved after SCRUM-1424 when present."""
    marks: list[Mark] = []
    for (name, latitude, longitude), mark in zip(mark_rows(inputs), inputs["marks"], strict=True):
        rounding = mark.get("rounding")
        role = mark.get("role")
        marks.append(
            (
                name,
                latitude,
                longitude,
                None if rounding is None else str(rounding),
                None if role is None else str(role),
            )
        )
    return marks


def _source_from_inputs(inputs: dict[str, Any], *, generated_at: datetime) -> PlanSource:
    """A saved plan's PDF source, with the mark roles kept in its snapshot."""
    source = sheet_source(inputs, generated_at=generated_at)
    return replace(
        source,
        rounding=tuple(mark.get("rounding") for mark in inputs["marks"]),
        roles=tuple(mark.get("role") for mark in inputs["marks"]),
    )


def refuse_a_gap(plan: Plan) -> None:
    """Refuse an export while a gap is open, naming it (SCRUM-1105).

    No file is written, so no file can be mistaken for a sailable track: a chartplotter cannot
    sail a hole. The plan page and the printed plan still show the gap, because they are for
    reading, not for sailing.
    """
    if not plan.gaps:
        return
    first = plan.gaps[0]
    more = len(plan.gaps) - 1
    also = f", and {more} more" if more else ""
    raise HTTPException(
        status.HTTP_409_CONFLICT,
        f"the plan has a gap on leg {first.index} "
        f"({first.from_waypoint} -> {first.to_waypoint}): {first.reason}{also}. "
        f"No file is written. {GAP_SENTENCE}",
    )


@router.post("/legs/{leg_id}/plans", response_model=PlanOut)
def plan_leg(leg_id: int, payload: PlanIn, request: Request, session: SessionDep) -> Plan:
    """Plan one leg from a posted course, one polar and the fetched wind and current series.

    The server fetches the series itself (SCRUM-1495); `conditions_source` carries the provenance
    back onto the sheet. A request that posts weather is refused at the schema boundary.

    Nothing is saved: the plan is a pure function of the course, the polar and the two vectors, so
    the same inputs give the same schedule. Saving arrives with the run page, which is where a
    person decides a plan is worth keeping.

    The per-address minute and the day's cap are counted by `WorkLimiter`, the middleware that wraps
    every route creating work (SCRUM-667), so this route admits nothing itself: a limit checked in
    each route is a limit the next route forgets.
    """
    return plan_for(
        session, leg_id, payload, request.app.state.limiter, request.app.state.conditions
    ).plan


@router.post(
    "/legs/{leg_id}/plans/saved",
    response_model=SavedPlanOut,
    status_code=status.HTTP_201_CREATED,
)
def save_plan(
    leg_id: int, payload: SavedPlanIn, request: Request, session: SessionDep
) -> SavedPlan:
    """Plan a leg and keep it: the numbers frozen with the inputs they came from (SCRUM-839).

    The evaluation is the same `_plan_for` every other plan route uses, so what is stored is the
    schedule the screen would have shown. The inputs are a snapshot of the boat, the polar and the
    course, the start, the conditions and their source, and the request itself; the plan document
    is the schedule, per-leg track points included. Nothing here re-reads those objects later.
    """
    planning = plan_for(
        session,
        leg_id,
        payload.request,
        request.app.state.limiter,
        request.app.state.conditions,
    )
    posted = payload.request
    saved = SavedPlan(
        leg=planning.leg,
        name=((payload.name or "").strip() or default_plan_name(posted.starts_at))[:120],
        plan=plan_document(planning.plan),
        inputs={
            "pins": snapshot(
                boat=planning.boat,
                polars=planning.polars,
                course=planning.course,
                tuning=planning.tuning.as_dict(),
            ),
            "starts_at": posted.starts_at.isoformat(),
            "conditions": planning.conditions.model_dump(mode="json"),
            "conditions_source": (
                None if planning.source is None else planning.source.model_dump(mode="json")
            ),
            "change_margin": planning.tuning.change_margin,
            "tuning": planning.tuning.as_dict(),
            "planning_model_version": PLANNING_MODEL_VERSION,
            "step_seconds": posted.step_seconds,
            "time_zone": planning.leg.event.time_zone,
            "course_name": planning.leg.name,
            "boat_dimensions": dimensions(planning.boat),
            "marks": [
                {
                    "name": mark.name,
                    "latitude": mark.latitude,
                    "longitude": mark.longitude,
                    "rounding": mark.rounding,
                    "role": mark.role,
                    "note": mark.note,
                }
                for mark in planning.course.marks
            ],
            "request": posted.model_dump(mode="json"),
        },
    )
    session.add(saved)
    session.flush()
    return saved


@router.get("/legs/{leg_id}/plans/saved", response_model=list[SavedPlanSummaryOut])
def list_saved_plans(leg_id: int, session: SessionDep) -> list[dict[str, Any]]:
    """The plans this leg keeps, newest first: one row each, not their schedules."""
    leg = leg_or_404(session, leg_id)
    return [summary(saved) for saved in reversed(leg.saved_plans)]


@router.get("/saved-plans/{saved_id}", response_model=SavedPlanOut)
def read_saved_plan(saved_id: int, session: SessionDep) -> SavedPlan:
    """One saved plan: its frozen schedule and the inputs it was computed from."""
    return saved_plan_or_404(session, saved_id)


@router.patch("/saved-plans/{saved_id}", response_model=SavedPlanOut)
def rename_saved_plan(saved_id: int, payload: SavedPlanPatch, session: SessionDep) -> SavedPlan:
    """Rename a saved plan; its numbers and its inputs do not move."""
    saved = saved_plan_or_404(session, saved_id)
    name = payload.name.strip()
    if not name:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "a saved plan's name cannot be blank"
        )
    saved.name = name[:120]
    session.flush()
    return saved


@router.delete("/saved-plans/{saved_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_saved_plan(saved_id: int, session: SessionDep) -> Response:
    """Remove a saved plan. The course, the boat and the polar it named are not touched."""
    session.delete(saved_plan_or_404(session, saved_id))
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/saved-plans/{saved_id}/gpx", response_class=Response)
def export_saved_plan_gpx(saved_id: int, session: SessionDep) -> Response:
    """The saved plan as GPX, rendered from the stored numbers (SCRUM-839)."""
    saved = saved_plan_or_404(session, saved_id)
    plan = plan_from_document(saved.plan)
    refuse_a_gap(plan)
    try:
        document = gpx_document(
            plan,
            _marks_from_inputs(saved.inputs),
            boat_name=str(saved.inputs["pins"]["boat"]["name"]),
            course_name=str(saved.inputs["course_name"]),
            change_margin=float(saved.inputs["change_margin"]),
            tuning=tuning_from_inputs(saved.inputs),
            payload=plan_export_payload(
                name=saved.name,
                created_at=saved.created_at,
                inputs=saved.inputs,
                plan=saved.plan,
            ),
        )
        check_gpx(document)
    except ValueError as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)) from error
    return Response(
        content=document,
        media_type="application/gpx+xml",
        headers={"content-disposition": f'attachment; filename="saved-plan-{saved.id}.gpx"'},
    )


@router.get("/saved-plans/{saved_id}/csv", response_class=Response)
def export_saved_plan_csv(saved_id: int, session: SessionDep) -> Response:
    """The saved plan as the cockpit's CSV, from the same stored schedule."""
    saved = saved_plan_or_404(session, saved_id)
    source = _source_from_inputs(saved.inputs, generated_at=saved.created_at)
    refuse_a_gap(plan_from_document(saved.plan))
    return Response(
        content=csv_document(
            plan_from_document(saved.plan),
            _marks_from_inputs(saved.inputs),
            polar=polar_line(source.polar_name, source.polar_source, source.polar_confidence),
            tuning=tuning_from_inputs(saved.inputs),
        ),
        media_type="text/csv; charset=utf-8",
        headers={"content-disposition": f'attachment; filename="saved-plan-{saved.id}.csv"'},
    )


@router.get("/saved-plans/{saved_id}/pdf", response_class=Response)
def export_saved_plan_pdf(saved_id: int, session: SessionDep) -> Response:
    """The saved plan as a printable sheet, carrying the provenance it was saved with."""
    saved = saved_plan_or_404(session, saved_id)
    refuse_a_gap(plan_from_document(saved.plan))
    return Response(
        content=pdf_document(
            plan_from_document(saved.plan),
            _marks_from_inputs(saved.inputs),
            _source_from_inputs(saved.inputs, generated_at=saved.created_at),
        ),
        media_type="application/pdf",
        headers={"content-disposition": f'attachment; filename="saved-plan-{saved.id}.pdf"'},
    )


@router.post("/legs/{leg_id}/plans/gpx", response_class=Response)
def export_plan_gpx(
    leg_id: int, payload: PlanIn, request: Request, session: SessionDep
) -> Response:
    """The same schedule as GPX 1.1, for a plotter.

    A plan has no id to export: the body that produces the schedule produces the file, and both go
    through `_plan_for`, so the two cannot describe different courses.
    """
    planning = plan_for(
        session, leg_id, payload, request.app.state.limiter, request.app.state.conditions
    )
    refuse_a_gap(planning.plan)
    try:
        document = gpx_document(
            planning.plan,
            _marks_for_course(planning.course),
            boat_name=planning.boat.name,
            course_name=planning.leg.name,
            change_margin=planning.tuning.change_margin,
            tuning=planning.tuning,
        )
        # The schema is checked here and not only in CI: a file a plotter refuses at the dock is
        # worse than a 422 that says what is wrong with it (SCRUM-605).
        check_gpx(document)
    except ValueError as error:
        # A course the conservative GPX shape cannot hold is refused with the count, not trimmed,
        # and a document the schema rejects is refused with the schema's reason.
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)) from error
    return Response(
        content=document,
        media_type="application/gpx+xml",
        headers={"content-disposition": f'attachment; filename="plan-leg-{leg_id}.gpx"'},
    )


@router.post("/legs/{leg_id}/plans.pdf", response_class=Response)
def export_plan_pdf(
    leg_id: int, payload: PlanIn, request: Request, session: SessionDep
) -> Response:
    """The same schedule as a printable plan: a cockpit sheet, then the plan behind it.

    The margin printed is the one this request carried, not the default: a crew has to be able to
    tell whether a sail change was suppressed by the threshold they chose.
    """
    planning = plan_for(
        session, leg_id, payload, request.app.state.limiter, request.app.state.conditions
    )
    refuse_a_gap(planning.plan)
    source = PlanSource(
        boat_name=planning.boat.name,
        boat_dimensions=dimensions(planning.boat),
        course_name=planning.leg.name,
        course_version=planning.course.version,
        polar_name=planning.polars.name,
        polar_source=planning.polars.source,
        polar_confidence=planning.polars.confidence,
        wind_from_deg=planning.conditions.wind_from_deg,
        wind_knots=planning.conditions.wind_knots,
        current_set_deg=planning.conditions.current_set_deg,
        current_drift_knots=planning.conditions.current_drift_knots,
        time_zone=planning.leg.event.time_zone,
        change_margin=planning.tuning.change_margin,
        adjustment_factor=planning.tuning.adjustment_factor,
        sail_change_penalty_seconds=planning.tuning.sail_change_penalty_seconds,
        tack_gybe_penalty_seconds=planning.tuning.tack_gybe_penalty_seconds,
        generated_at=datetime.now(UTC),
        rounding=tuple(mark.rounding for mark in planning.course.marks),
        roles=tuple(mark.role for mark in planning.course.marks),
        conditions_source=(planning.source.source if planning.source is not None else None),
        conditions_mode=(planning.source.mode if planning.source is not None else None),
        conditions_detail=(planning.source.detail if planning.source is not None else None),
        conditions_retrieved_at=(
            planning.source.retrieved_at if planning.source is not None else None
        ),
        conditions_model_run_at=(
            planning.source.model_run_at if planning.source is not None else None
        ),
        conditions_resolution_km=(
            planning.source.resolution_km if planning.source is not None else None
        ),
        conditions_per_leg=planning.per_leg,
    )
    return Response(
        content=pdf_document(planning.plan, _marks_for_course(planning.course), source),
        media_type="application/pdf",
        headers={"content-disposition": f'attachment; filename="plan-leg-{leg_id}.pdf"'},
    )


@router.post("/legs/{leg_id}/plans.csv", response_class=Response)
def export_plan_csv(
    leg_id: int, payload: PlanIn, request: Request, session: SessionDep
) -> Response:
    """The same schedule as a CSV the cockpit can read, from the same evaluation as the JSON."""
    planning = plan_for(
        session, leg_id, payload, request.app.state.limiter, request.app.state.conditions
    )
    refuse_a_gap(planning.plan)
    return Response(
        content=csv_document(
            planning.plan,
            _marks_for_course(planning.course),
            polar=polar_line(
                planning.polars.name,
                planning.polars.source,
                planning.polars.confidence,
            ),
            tuning=planning.tuning,
        ),
        media_type="text/csv; charset=utf-8",
        headers={"content-disposition": f'attachment; filename="plan-leg-{leg_id}.csv"'},
    )
