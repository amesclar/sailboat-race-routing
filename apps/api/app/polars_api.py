"""Polar sets: the sample, the import, the estimate and one speed (SCRUM-993)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Response, status

from app.boat_types import (
    hull_for,
)
from app.dependencies import SessionDep, boat_or_404, polars_for_boat
from app.models import (
    PolarPoint,
    PolarSet,
)
from app.polar_sets import hull_of, parsed_cells, store_on_hull, write_table
from app.polars import (
    ESTIMATE_SOURCE,
    PolarImportError,
    PolarTable,
    estimate,
    sample_csv,
)
from app.schemas import (
    PolarEstimateIn,
    PolarImportIn,
    PolarSetIn,
    PolarSetOut,
    PolarSpeedOut,
    PolarTableIn,
)

router = APIRouter()


def _source_of(payload: PolarImportIn) -> str:
    """The crew's line, kept as typed; only a request that says nothing gets the route's words.

    An empty line is a real answer — nobody knows where the table came from — so it is stored
    empty and shown as "source not given" wherever the table is read (SCRUM-1040).
    """
    if payload.source is not None:
        return payload.source
    return f"{payload.format.upper()} upload through the JSON API"


@router.post(
    "/boats/{boat_id}/polar-sets",
    response_model=PolarSetOut,
    status_code=status.HTTP_201_CREATED,
)
def create_polar_set(boat_id: int, payload: PolarSetIn, session: SessionDep) -> PolarSet:
    """Store a table against the boat's hull, labelled with its source and confidence."""
    boat = boat_or_404(session, boat_id)
    cells = [(point.twa_deg, point.tws_knots, point.speed_knots) for point in payload.points]
    return store_on_hull(session, boat, payload.name, payload.source, payload.confidence, cells)


@router.get("/polar-sets/sample", response_class=Response)
def polar_sample() -> Response:
    """The sample table a crew downloads and imports (SCRUM-968).

    A crew with no table of its own needs one the importer accepts before it can learn the form;
    this is that table, served as a file rather than described in words.
    """
    return Response(
        content=sample_csv(),
        media_type="text/csv",
        headers={"content-disposition": 'attachment; filename="polar-sample.csv"'},
    )


@router.put("/polar-sets/{polar_set_id}", response_model=PolarSetOut)
def update_polar_table(polar_set_id: int, payload: PolarTableIn, session: SessionDep) -> PolarSet:
    """Replace the speeds of one polar table; its name, source and confidence stay (SCRUM-1363)."""
    table = session.get(PolarSet, polar_set_id)
    if table is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"polar set {polar_set_id} not found")
    cells = [(point.twa_deg, point.tws_knots, point.speed_knots) for point in payload.points]
    try:
        # The same grid check an imported file gets: a gap or a repeated cell is refused.
        PolarTable.from_points(cells)
    except PolarImportError as error:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(error)) from error
    table.points.clear()
    table.version += 1
    session.flush()
    table.points = [
        PolarPoint(twa_deg=twa, tws_knots=tws, speed_knots=speed) for twa, tws, speed in cells
    ]
    session.flush()
    return table


@router.get("/boats/{boat_id}/polar-sets", response_model=list[PolarSetOut])
def list_polar_sets(boat_id: int, session: SessionDep) -> list[PolarSet]:
    """The table this boat reads: its hull's, or none until the hull has one (SCRUM-973)."""
    hull = hull_for(session, boat_or_404(session, boat_id))
    return [] if hull is None else list(hull.polar_sets)


@router.get("/boat-types/{type_id}/polar-sets", response_model=list[PolarSetOut])
def list_hull_polar_sets(type_id: int, session: SessionDep) -> list[PolarSet]:
    """The table a hull owns, which every boat of it reads (SCRUM-973)."""
    return list(hull_of(session, type_id).polar_sets)


@router.post(
    "/boat-types/{type_id}/polar-sets/import",
    response_model=PolarSetOut,
    status_code=status.HTTP_201_CREATED,
)
def import_hull_polar_set(type_id: int, payload: PolarImportIn, session: SessionDep) -> PolarSet:
    """Import a table on the hull itself, so every boat of it reads the new numbers."""
    hull = hull_of(session, type_id)
    cells = parsed_cells(payload)
    source = _source_of(payload)
    return write_table(session, hull, payload.name, source, payload.confidence, cells)


@router.post(
    "/boats/{boat_id}/polar-sets/estimate",
    response_model=PolarSetOut,
    status_code=status.HTTP_201_CREATED,
)
def estimate_polar_set(boat_id: int, payload: PolarEstimateIn, session: SessionDep) -> PolarSet:
    """Attach a parametric polar from the hull dimensions, labelled `estimated`, never verified."""
    return store_on_hull(
        session,
        boat_or_404(session, boat_id),
        payload.name,
        ESTIMATE_SOURCE,
        "estimated",
        list(estimate(payload.loa_m, payload.beam_m, payload.draft_m)),
    )


@router.post(
    "/boats/{boat_id}/polar-sets/import",
    response_model=PolarSetOut,
    status_code=status.HTTP_201_CREATED,
)
def import_polar_set(boat_id: int, payload: PolarImportIn, session: SessionDep) -> PolarSet:
    """Import a CSV or Excel polar, refusing a malformed file with the cell that is wrong."""
    boat = boat_or_404(session, boat_id)
    cells = parsed_cells(payload)
    source = _source_of(payload)
    return store_on_hull(session, boat, payload.name, source, payload.confidence, cells)


@router.get("/boats/{boat_id}/polar-sets/{polar_set_id}/speed", response_model=PolarSpeedOut)
def polar_speed(
    boat_id: int,
    polar_set_id: int,
    twa: Annotated[float, Query(ge=0, le=180, description="true wind angle in degrees")],
    tws: Annotated[float, Query(gt=0, description="true wind speed in knots")],
    session: SessionDep,
) -> PolarSpeedOut:
    """Interpolate one boatspeed, carrying the polar's provenance and whether it was clamped."""
    boat = boat_or_404(session, boat_id)
    polars = polars_for_boat(session, polar_set_id, boat)
    table = PolarTable.from_points(
        (point.twa_deg, point.tws_knots, point.speed_knots) for point in polars.points
    )
    speed, outside = table.speed(twa, tws)
    return PolarSpeedOut(
        speed_knots=speed,
        twa_deg=twa,
        tws_knots=tws,
        outside_range=outside,
        confidence=polars.confidence,
        source=polars.source,
    )
