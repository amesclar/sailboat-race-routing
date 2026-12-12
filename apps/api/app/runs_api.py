"""Runs: create, read, export, import and delete (SCRUM-993)."""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, Response, status
from sqlalchemy import select

from app.dependencies import (
    SessionDep,
    boat_or_404,
    course_for_leg,
    leg_or_404,
    polars_for_boat,
    run_or_404,
)
from app.models import (
    Run,
)
from app.schemas import (
    RunDocument,
    RunIn,
    RunOut,
)

router = APIRouter()


@router.post("/runs", response_model=RunOut, status_code=status.HTTP_201_CREATED)
def create_run(payload: RunIn, session: SessionDep) -> Run:
    """Save a named run, pinned to the boat, polar set and course it was planned from."""
    leg = leg_or_404(session, payload.leg_id)
    boat = boat_or_404(session, payload.boat_id)
    polars = polars_for_boat(session, payload.polar_set_id, boat)
    course = course_for_leg(session, payload.course_id, leg)

    run = Run.plan(payload.name, leg=leg, boat=boat, polars=polars, course=course)
    session.add(run)
    session.flush()
    return run


@router.get("/runs", response_model=list[RunOut])
def list_runs(session: SessionDep) -> list[Run]:
    """Every saved run, oldest first."""
    return list(session.scalars(select(Run).order_by(Run.id)))


@router.get("/runs/{run_id}", response_model=RunOut)
def read_run(run_id: int, session: SessionDep) -> Run:
    """One saved run and the values it pinned."""
    return run_or_404(session, run_id)


@router.delete("/runs/{run_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_run(run_id: int, session: SessionDep) -> Response:
    """Remove a saved run."""
    session.delete(run_or_404(session, run_id))
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/runs/{run_id}/export", response_model=RunDocument)
def export_run(run_id: int, session: SessionDep) -> RunDocument:
    """Write a run out as a file: its name and the values it pinned, unchanged."""
    run = run_or_404(session, run_id)
    return RunDocument(name=run.name, exported_at=datetime.now(UTC), pins=run.pins)


@router.post(
    "/legs/{leg_id}/runs/import",
    response_model=RunOut,
    status_code=status.HTTP_201_CREATED,
)
def import_run(leg_id: int, payload: RunDocument, session: SessionDep) -> Run:
    """Read a run back in beside the leg it is planned for, keeping its name and its pins."""
    leg = leg_or_404(session, leg_id)
    run = Run(name=payload.name, leg=leg, pins=payload.pins)
    session.add(run)
    session.flush()
    return run
