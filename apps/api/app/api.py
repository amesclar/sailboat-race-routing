"""The JSON API: boats, their inventory and polars, events, courses and pinned runs.

Every route works inside one transaction (`get_session`), and every route that names more than one
object checks the relation between them: a polar set must belong to the boat being planned, a
course must belong to the leg being planned. A payload that names something it does not own is
refused with 409 rather than quietly used.
"""

from __future__ import annotations

import base64
import binascii
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any, Literal, NamedTuple

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session
from weather_core.providers.open_meteo import QuotaExceededError

from app import depth_mask, geocode, land_mask
from app.boat_types import (
    cells_of,
    hull_for,
    same_cells,
    stored_type,
    table_of,
    table_rows,
)
from app.config import get_settings
from app.coordinates import CoordinateRefusal, Position, parse_position
from app.db import session_scope
from app.evaluate import (
    Conditions,
    Plan,
    SailRule,
    default_rules_for,
    evaluate,
)
from app.exports import csv_document, format_time, gpx_document
from app.geo import distance_nm
from app.gpxcheck import check_gpx
from app.intake import IntakeRefusal, SiNorDocument, SiNorImport, draft
from app.limits import PlanLimiter
from app.models import (
    BoatProfile,
    BoatType,
    Course,
    CourseIntake,
    CourseUnplaceable,
    Event,
    Leg,
    Mark,
    MarkPlace,
    MarkSource,
    Place,
    PolarPoint,
    PolarSet,
    Run,
    Sail,
    SavedPlan,
    snapshot,
)
from app.pdf import PlanSource, pdf_document
from app.places import needs_review, normalise_aliases, precision_m, short_code, unique_code
from app.polars import (
    ESTIMATE_SOURCE,
    PolarImportError,
    PolarTable,
    estimate,
    parse_grid,
    parse_workbook,
    sample_csv,
)
from app.routing import HeldField, PlaceField, SeriesField, route_plan, shortest_step_seconds
from app.schemas import (
    BoatIn,
    BoatOut,
    BoatPatch,
    BoatTypeIn,
    BoatTypeOut,
    ConditionsIn,
    ConditionsOut,
    ConditionsSeriesIn,
    ConditionsSourceIn,
    CourseConfirmIn,
    CourseImportOut,
    CourseIn,
    CourseOut,
    CurrentOut,
    CurrentSampleOut,
    EventIn,
    EventOut,
    ForecastModelOut,
    ImportedMarkOut,
    PlaceIn,
    PlaceLookupOut,
    PlaceOut,
    PlacePatch,
    PlanIn,
    PlanOut,
    PolarEstimateIn,
    PolarImportIn,
    PolarSetIn,
    PolarSetOut,
    PolarSpeedOut,
    ProvenanceOut,
    RunDocument,
    RunIn,
    RunOut,
    SailIn,
    SailOrder,
    SailOut,
    SavedPlanIn,
    SavedPlanOut,
    SavedPlanPatch,
    SavedPlanSummaryOut,
    TideOut,
    TideSampleOut,
    WaveSampleOut,
    WavesOut,
    WindOut,
    WindSampleOut,
)
from app.stored import (
    mark_rows,
    plan_document,
    plan_from_document,
    sheet_source,
    summary,
)
from app.weather import (
    ARCHIVE_START,
    FORECAST_HORIZON_DAYS,
    WIND_MODELS,
    ConditionsError,
    ConditionsSeries,
    ConditionsService,
    CurrentSample,
    PlaceCurrent,
    Provenance,
    WindSample,
    conditions_series,
)

router = APIRouter(prefix="/v1", tags=["race planning"])


def get_session(request: Request) -> Iterator[Session]:
    """One transaction per request: commit when the handler returns, roll back when it raises."""
    with session_scope(request.app.state.session_factory) as session:
        yield session


SessionDep = Annotated[Session, Depends(get_session)]


def _boat(session: Session, boat_id: int) -> BoatProfile:
    boat = session.get(BoatProfile, boat_id)
    if boat is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"boat {boat_id} not found")
    return boat


def _leg(session: Session, leg_id: int) -> Leg:
    leg = session.get(Leg, leg_id)
    if leg is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"leg {leg_id} not found")
    return leg


def _run(session: Session, run_id: int) -> Run:
    run = session.get(Run, run_id)
    if run is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"run {run_id} not found")
    return run


def _saved_plan(session: Session, saved_id: int) -> SavedPlan:
    saved = session.get(SavedPlan, saved_id)
    if saved is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"saved plan {saved_id} not found")
    return saved


def _sail(boat: BoatProfile, sail_id: int) -> Sail:
    for sail in boat.sails:
        if sail.id == sail_id:
            return sail
    raise HTTPException(status.HTTP_404_NOT_FOUND, f"sail {sail_id} is not on boat {boat.id}")


def _course_for(session: Session, course_id: int, leg: Leg) -> Course:
    course = session.get(Course, course_id)
    if course is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"course {course_id} not found")
    if course.leg_id != leg.id:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"course {course.id} does not belong to leg {leg.id}",
        )
    return course


def _polars_for(session: Session, polar_set_id: int, boat: BoatProfile) -> PolarSet:
    """The table a run names, refused unless it is the table of the boat's hull (SCRUM-973)."""
    polars = session.get(PolarSet, polar_set_id)
    if polars is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"polar set {polar_set_id} not found")
    hull = hull_for(session, boat)
    if hull is None or polars.boat_type_id != hull.id:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"polar set {polars.id} is not the table of boat {boat.id}'s hull {boat.type}",
        )
    return polars


def _parsed_cells(payload: PolarImportIn | BoatTypeIn) -> list[tuple[float, float, float]]:
    """Read a posted polar file, refusing a malformed one with the cell that is wrong.

    One reader for a boat's table and a type's default, so the two cannot disagree about what a
    table is (SCRUM-951).
    """
    try:
        if payload.format == "xlsx":
            cells = parse_workbook(
                base64.b64decode(payload.data, validate=True),
                header_row=payload.header_row,
                twa_column=payload.twa_column,
            )
        else:
            cells = parse_grid(
                payload.data, header_row=payload.header_row, twa_column=payload.twa_column
            )
        # Building the table here validates the grid as rectangular before anything is stored.
        PolarTable.from_points(cells)
    except (PolarImportError, binascii.Error) as error:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(error)) from error
    return cells


@router.get("/boat-types", response_model=list[BoatTypeOut])
def list_boat_types(session: SessionDep) -> list[BoatType]:
    """Every hull a crew added, oldest first (SCRUM-951)."""
    return list(session.scalars(select(BoatType).order_by(BoatType.id)))


@router.post("/boat-types", response_model=BoatTypeOut, status_code=status.HTTP_201_CREATED)
def create_boat_type(payload: BoatTypeIn, session: SessionDep) -> BoatType:
    """Add a hull and the table every boat of it starts from (SCRUM-951).

    The table is read and checked before anything is written, so a file that does not parse leaves
    no half-made type behind. A name already stored is refused rather than shadowed.
    """
    name = " ".join(payload.name.split())
    clash = stored_type(session, name)
    if clash is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, f"the type {clash.name} is already stored")
    boat_type = BoatType(
        name=name,
        loa_m=payload.loa_m,
        beam_m=payload.beam_m,
        draft_m=payload.draft_m,
        source=payload.source.strip() or f"{payload.format.upper()} upload through the JSON API",
    )
    session.add(boat_type)
    session.flush()
    boat_type.polar_sets.append(
        table_rows(_parsed_cells(payload), f"{name} polar", boat_type.source, "generic")
    )
    session.flush()
    return boat_type


@router.put("/boat-types/{type_id}", response_model=BoatTypeOut)
def update_boat_type(type_id: int, payload: BoatTypeIn, session: SessionDep) -> BoatType:
    """Replace a type's table and dimensions; the boats already saved keep their copy."""
    boat_type = session.get(BoatType, type_id)
    if boat_type is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"boat type {type_id} not found")
    name = " ".join(payload.name.split())
    clash = stored_type(session, name)
    if clash is not None and clash.id != boat_type.id:
        raise HTTPException(status.HTTP_409_CONFLICT, f"the type {clash.name} is already stored")
    # Parsed before the fields are touched: a refused table leaves the stored type as it was.
    cells = _parsed_cells(payload)
    boat_type.name = name
    boat_type.loa_m = payload.loa_m
    boat_type.beam_m = payload.beam_m
    boat_type.draft_m = payload.draft_m
    boat_type.source = (
        payload.source.strip() or f"{payload.format.upper()} upload through the JSON API"
    )
    table = table_of(boat_type)
    _write_table(
        session,
        boat_type,
        f"{name} polar",
        boat_type.source,
        table.confidence if table is not None else "generic",
        cells,
    )
    return boat_type


@router.post("/boats", response_model=BoatOut, status_code=status.HTTP_201_CREATED)
def create_boat(payload: BoatIn, session: SessionDep) -> BoatProfile:
    """Create a boat; its inventory starts from the default sails.

    A boat of a type a crew added starts with its copy of that type's default table (SCRUM-951),
    so it can be planned with at once. Only the J/120 has a seed: every other table is uploaded.
    """
    boat = BoatProfile.create(
        payload.name,
        boat_type=payload.type,
        loa_m=payload.loa_m,
        beam_m=payload.beam_m,
        draft_m=payload.draft_m,
    )
    session.add(boat)
    # Flushed here, not left to the transaction's commit: the response is serialised before the
    # dependency closes, and an unflushed row has no id to serialise.
    session.flush()
    return boat


@router.get("/boats", response_model=list[BoatOut])
def list_boats(session: SessionDep) -> list[BoatProfile]:
    """Every boat, oldest first."""
    return list(session.scalars(select(BoatProfile).order_by(BoatProfile.id)))


@router.get("/boats/{boat_id}", response_model=BoatOut)
def read_boat(boat_id: int, session: SessionDep) -> BoatProfile:
    """One boat and its inventory."""
    return _boat(session, boat_id)


@router.patch("/boats/{boat_id}", response_model=BoatOut)
def update_boat(boat_id: int, payload: BoatPatch, session: SessionDep) -> BoatProfile:
    """Change a boat's details; every edit bumps its version, so later runs see a new one."""
    boat = _boat(session, boat_id)
    for field, value in payload.model_dump(exclude_unset=True).items():
        if value is not None:
            setattr(boat, field, value)
    boat.version += 1
    session.flush()
    return boat


@router.delete("/boats/{boat_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_boat(boat_id: int, session: SessionDep) -> Response:
    """Remove a boat, its inventory and its polar sets. Saved runs keep their pins."""
    session.delete(_boat(session, boat_id))
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/boats/{boat_id}/sails", response_model=SailOut, status_code=status.HTTP_201_CREATED)
def add_sail(boat_id: int, payload: SailIn, session: SessionDep) -> Sail:
    """Add a sail to the inventory, after the ones already there."""
    boat = _boat(session, boat_id)
    sail = Sail(name=payload.name, position=len(boat.sails))
    boat.sails.append(sail)
    boat.version += 1
    session.flush()
    return sail


@router.patch("/boats/{boat_id}/sails/{sail_id}", response_model=SailOut)
def rename_sail(boat_id: int, sail_id: int, payload: SailIn, session: SessionDep) -> Sail:
    """Rename a sail; its position is unchanged."""
    boat = _boat(session, boat_id)
    sail = _sail(boat, sail_id)
    sail.name = payload.name
    boat.version += 1
    return sail


@router.delete("/boats/{boat_id}/sails/{sail_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_sail(boat_id: int, sail_id: int, session: SessionDep) -> Response:
    """Remove a sail from the inventory."""
    boat = _boat(session, boat_id)
    boat.sails.remove(_sail(boat, sail_id))
    boat.version += 1
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.put("/boats/{boat_id}/sails/order", response_model=list[SailOut])
def reorder_sails(boat_id: int, payload: SailOrder, session: SessionDep) -> list[Sail]:
    """Set the inventory order; the payload must name every sail of the boat exactly once."""
    boat = _boat(session, boat_id)
    by_id = {sail.id: sail for sail in boat.sails}
    if set(payload.ids) != set(by_id) or len(payload.ids) != len(by_id):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            f"ids must name every sail of boat {boat.id} exactly once",
        )
    for position, sail_id in enumerate(payload.ids):
        by_id[sail_id].position = position
    boat.version += 1
    return [by_id[sail_id] for sail_id in payload.ids]


@router.post(
    "/boats/{boat_id}/polar-sets",
    response_model=PolarSetOut,
    status_code=status.HTTP_201_CREATED,
)
def create_polar_set(boat_id: int, payload: PolarSetIn, session: SessionDep) -> PolarSet:
    """Store a table against the boat's hull, labelled with its source and confidence."""
    boat = _boat(session, boat_id)
    cells = [(point.twa_deg, point.tws_knots, point.speed_knots) for point in payload.points]
    return _store_on_hull(session, boat, payload.name, payload.source, payload.confidence, cells)


def _hull_of(session: Session, type_id: int) -> BoatType:
    """The stored hull, refused by id when no crew added it."""
    boat_type = session.get(BoatType, type_id)
    if boat_type is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"boat type {type_id} not found")
    return boat_type


def _write_table(
    session: Session,
    hull: BoatType,
    name: str,
    source: str,
    confidence: str,
    cells: list[tuple[float, float, float]],
) -> PolarSet:
    """Write a table on a hull: one hull carries one, so a second upload replaces the first."""
    table = table_of(hull)
    if table is None:
        table = PolarSet(name=name, source=source, confidence=confidence, points=[])
        hull.polar_sets.append(table)
        session.flush()
    else:
        table.name = name
        table.source = source
        table.confidence = confidence
        table.version += 1
        # Cleared before the new rows arrive: a cell keeps its angle and wind speed, so the
        # table's unique key would otherwise refuse the replacement it is meant to allow.
        table.points.clear()
        session.flush()
    table.points = [
        PolarPoint(twa_deg=twa, tws_knots=tws, speed_knots=speed) for twa, tws, speed in cells
    ]
    session.flush()
    return table


def _store_on_hull(
    session: Session,
    boat: BoatProfile,
    name: str,
    source: str,
    confidence: str,
    cells: list[tuple[float, float, float]],
) -> PolarSet:
    """Store a table uploaded from a boat on the hull that table belongs to (SCRUM-973).

    The rule the crew asked for: a hull with no table takes the first one, so that boat's numbers
    are the class's. A table equal to the hull's is stored once, not twice. A table that differs
    is this boat's own numbers, so the boat becomes its own hull named `<Type> (boat name)` and
    the crew can rename it. A stored plan keeps the table it froze.
    """
    hull = hull_for(session, boat)
    if hull is not None:
        table = table_of(hull)
        if table is not None and same_cells(cells, cells_of(table)):
            return table
        if table is not None:
            own = f"{boat.type} ({boat.name})"
            hull = stored_type(session, own)
            if hull is None:
                hull = BoatType(
                    name=own,
                    loa_m=boat.loa_m,
                    beam_m=boat.beam_m,
                    draft_m=boat.draft_m,
                    source=f"{boat.name}'s own table, uploaded from boat {boat.id}",
                )
                session.add(hull)
                session.flush()
            boat.type = own
            boat.version += 1
    else:
        hull = BoatType(
            name=boat.type,
            loa_m=boat.loa_m,
            beam_m=boat.beam_m,
            draft_m=boat.draft_m,
            source=f"the first table uploaded from {boat.name}",
        )
        session.add(hull)
        session.flush()
    return _write_table(session, hull, name, source, confidence, cells)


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


@router.get("/boats/{boat_id}/polar-sets", response_model=list[PolarSetOut])
def list_polar_sets(boat_id: int, session: SessionDep) -> list[PolarSet]:
    """The table this boat reads: its hull's, or none until the hull has one (SCRUM-973)."""
    hull = hull_for(session, _boat(session, boat_id))
    return [] if hull is None else list(hull.polar_sets)


@router.get("/boat-types/{type_id}/polar-sets", response_model=list[PolarSetOut])
def list_hull_polar_sets(type_id: int, session: SessionDep) -> list[PolarSet]:
    """The table a hull owns, which every boat of it reads (SCRUM-973)."""
    return list(_hull_of(session, type_id).polar_sets)


@router.post(
    "/boat-types/{type_id}/polar-sets/import",
    response_model=PolarSetOut,
    status_code=status.HTTP_201_CREATED,
)
def import_hull_polar_set(type_id: int, payload: PolarImportIn, session: SessionDep) -> PolarSet:
    """Import a table on the hull itself, so every boat of it reads the new numbers."""
    hull = _hull_of(session, type_id)
    cells = _parsed_cells(payload)
    source = payload.source or f"{payload.format.upper()} upload through the JSON API"
    return _write_table(session, hull, payload.name, source, payload.confidence, cells)


@router.post(
    "/boats/{boat_id}/polar-sets/estimate",
    response_model=PolarSetOut,
    status_code=status.HTTP_201_CREATED,
)
def estimate_polar_set(boat_id: int, payload: PolarEstimateIn, session: SessionDep) -> PolarSet:
    """Attach a parametric polar from the hull dimensions, labelled `estimated`, never verified."""
    return _store_on_hull(
        session,
        _boat(session, boat_id),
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
    boat = _boat(session, boat_id)
    cells = _parsed_cells(payload)
    source = payload.source or f"{payload.format.upper()} upload through the JSON API"
    return _store_on_hull(session, boat, payload.name, source, payload.confidence, cells)


@router.get("/boats/{boat_id}/polar-sets/{polar_set_id}/speed", response_model=PolarSpeedOut)
def polar_speed(
    boat_id: int,
    polar_set_id: int,
    twa: Annotated[float, Query(ge=0, le=180, description="true wind angle in degrees")],
    tws: Annotated[float, Query(gt=0, description="true wind speed in knots")],
    session: SessionDep,
) -> PolarSpeedOut:
    """Interpolate one boatspeed, carrying the polar's provenance and whether it was clamped."""
    boat = _boat(session, boat_id)
    polars = _polars_for(session, polar_set_id, boat)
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


def _provenance_out(provenance: Provenance, now: datetime) -> ProvenanceOut:
    """A series' provenance with the age computed once, at the moment it is served."""
    return ProvenanceOut(
        source=provenance.source,
        mode=provenance.mode,
        detail=provenance.detail,
        resolution_km=provenance.resolution_km,
        retrieved_at=provenance.retrieved_at,
        model_run_at=provenance.model_run_at,
        age_hours=provenance.age_hours(now),
    )


@router.get("/forecast-models", response_model=list[ForecastModelOut])
def read_forecast_models() -> list[ForecastModelOut]:
    """The wind models a plan may be made with, in the order the planner tries them (SCRUM-842).

    Each entry says what it covers and how old it is: the area, the grid, how often a new run
    exists, how far ahead it forecasts and where its archive begins. The list is the planner's own
    models, not a catalogue of everything a provider serves.
    """
    return [
        ForecastModelOut(
            id=model.id,
            label=model.label,
            resolution_km=model.resolution_km,
            area=model.area,
            update_hours=model.update_hours,
            forecast_horizon_hours=FORECAST_HORIZON_DAYS * 24,
            archive_starts_on=ARCHIVE_START,
        )
        for model in WIND_MODELS
    ]


@router.get("/conditions", response_model=ConditionsOut)
def read_conditions(
    request: Request,
    latitude: Annotated[float, Query(ge=-90, le=90)],
    longitude: Annotated[float, Query(ge=-180, le=180)],
    start: Annotated[datetime, Query(description="window start, with a timezone")],
    end: Annotated[datetime, Query(description="window end, with a timezone")],
    mode: Annotated[Literal["auto", "forecast", "archived"], Query()] = "auto",
    model: Annotated[
        str | None, Query(description="a wind model id from /v1/forecast-models")
    ] = None,
) -> ConditionsOut:
    """Wind, current and tide for one point and window, each with its source and age.

    A past window is answered from the archived model output, a future one from the forecast, and a
    window that lands outside either is refused with the window named rather than approximated.
    `model` is the model the crew chose; given, it is asked alone, and its refusal names it.
    """
    service: ConditionsService = request.app.state.conditions
    try:
        report = service.report(latitude, longitude, start, end, mode, model=model)
    except QuotaExceededError as error:
        # A spent upstream quota is a named 503: the source will answer again at `reset_at`, and a
        # 502 would tell the crew to try the same request immediately.
        reset = f"; it resets at {error.reset_at.isoformat()}" if error.reset_at else ""
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            f"Open-Meteo request limit reached{reset}",
        ) from error
    except ConditionsError as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)) from error
    now = service.clock()
    wind = _provenance_out(report.wind.provenance, now)
    current = _provenance_out(report.current.provenance, now)
    return ConditionsOut(
        latitude=report.latitude,
        longitude=report.longitude,
        start=report.start,
        end=report.end,
        wind=WindOut(
            **wind.model_dump(),
            samples=[
                WindSampleOut(at=sample.at, from_deg=sample.from_deg, knots=sample.knots)
                for sample in report.wind.samples
            ],
        ),
        current=CurrentOut(
            **current.model_dump(),
            stations=list(report.current.stations),
            samples=[
                CurrentSampleOut(
                    at=sample.at, set_deg=sample.set_deg, drift_knots=sample.drift_knots
                )
                for sample in report.current.samples
            ],
        ),
        tide=(
            TideOut(
                station=report.tide.station.id,
                station_name=report.tide.station.name,
                datum=report.tide.datum,
                provenance=_provenance_out(report.tide.provenance, now),
                samples=[
                    TideSampleOut(at=sample.at, height_m=sample.height_m, datum=sample.datum)
                    for sample in report.tide.samples
                ],
            )
            if report.tide is not None
            else None
        ),
        waves=(
            WavesOut(
                **_provenance_out(report.waves.provenance, now).model_dump(),
                samples=[
                    WaveSampleOut(
                        at=sample.at,
                        height_m=sample.height_m,
                        period_s=sample.period_s,
                        direction_deg=sample.direction_deg,
                    )
                    for sample in report.waves.samples
                ],
            )
            if report.waves is not None
            else None
        ),
        warnings=list(report.warnings),
    )


@router.post("/events", response_model=EventOut, status_code=status.HTTP_201_CREATED)
def create_event(payload: EventIn, session: SessionDep) -> Event:
    """Create a race weekend with its legs."""
    event = Event(
        name=payload.name,
        starts_on=payload.starts_on,
        time_zone=payload.time_zone,
        legs=[
            Leg(number=leg.number, name=leg.name, starts_at=leg.starts_at) for leg in payload.legs
        ],
    )
    session.add(event)
    session.flush()
    return event


@router.get("/events", response_model=list[EventOut])
def list_events(session: SessionDep) -> list[Event]:
    """Every event, oldest first."""
    return list(session.scalars(select(Event).order_by(Event.id)))


def _place_out(place: Place) -> PlaceOut:
    """A stored place with both notations and the precision its capture implies."""
    point = Position(latitude=place.latitude, longitude=place.longitude)
    return PlaceOut(
        id=place.id,
        venue=place.venue,
        name=place.name,
        code=place.code,
        latitude=place.latitude,
        longitude=place.longitude,
        kind=place.kind,
        status=place.status,
        method=place.method,
        zoom=place.zoom,
        precision_m=place.precision_m,
        needs_review=needs_review(place.zoom),
        captured_by=place.captured_by,
        captured_at=place.captured_at,
        aliases=list(place.aliases),
        coordinate_decimal=point.decimal(),
        coordinate_minutes=point.degrees_minutes(),
    )


def _claim_names(
    session: Session,
    venue: str,
    name: str,
    aliases: list[str],
    *,
    excluding: int | None = None,
) -> None:
    """Refuse a name or alias another place at the venue already answers to.

    Two places with the same handle is how a crew places the wrong buoy: the library offers a
    match and cannot say which one the document meant.
    """
    claimed: dict[str, str] = {}
    for other in session.scalars(select(Place).where(Place.venue == venue)):
        if other.id == excluding:
            continue
        for label in [other.name, *other.aliases]:
            claimed[label.casefold()] = other.name
    for label in [name, *aliases]:
        clash = claimed.get(label.casefold())
        if clash is not None:
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                f"'{label}' already names place '{clash}' at {venue}; one name is one mark",
            )


@router.post("/places", response_model=PlaceOut, status_code=status.HTTP_201_CREATED)
def create_place(payload: PlaceIn, session: SessionDep) -> PlaceOut:
    """Save a chart position the crew captured, as the chart prints it."""
    venue = " ".join(payload.venue.split())
    name = " ".join(payload.name.split())
    try:
        point = parse_position(payload.position)
    except CoordinateRefusal as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, f"position: {error}") from error
    aliases = normalise_aliases(payload.aliases, name)
    _claim_names(session, venue, name, aliases)
    taken = [row.code for row in session.scalars(select(Place).where(Place.venue == venue))]
    if payload.code is not None and payload.code.upper() in {code.upper() for code in taken}:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"code '{payload.code.upper()}' is already used at {venue}",
        )
    place = Place(
        venue=venue,
        name=name,
        code=unique_code(payload.code or short_code(name), taken),
        latitude=point.latitude,
        longitude=point.longitude,
        kind=payload.kind,
        method=payload.method,
        zoom=payload.zoom,
        precision_m=precision_m(point.latitude, payload.zoom),
        captured_by=payload.captured_by.strip() or "crew",
        aliases=aliases,
    )
    session.add(place)
    session.flush()
    return _place_out(place)


@router.get("/places", response_model=list[PlaceOut])
def search_places(
    session: SessionDep,
    venue: str | None = None,
    q: str | None = None,
) -> list[PlaceOut]:
    """The place library, by venue, filtered on name, code or alias.

    A venue narrows the list; without one the search is global, which is what the next race's
    document needs when it names a mark a previous race already placed.
    """
    query = select(Place).order_by(Place.name)
    if venue is not None:
        query = query.where(Place.venue == " ".join(venue.split()))
    rows = list(session.scalars(query))
    needle = " ".join((q or "").split()).casefold()
    if needle:
        rows = [
            row
            for row in rows
            if needle in row.name.casefold()
            or needle in row.code.casefold()
            or any(needle in alias.casefold() for alias in row.aliases)
        ]
    return [_place_out(row) for row in rows]


@router.get(
    "/place-lookup",
    response_model=list[PlaceLookupOut],
    responses={
        502: {"description": "The lookup service failed or answered something that is not a place"}
    },
)
def lookup_places(
    q: Annotated[str, Query(min_length=2, max_length=80)],
) -> list[PlaceLookupOut]:
    """A place name looked up on OpenStreetMap's Nominatim (SCRUM-954).

    The bar's field asks this, not the saved places: the owner's point was that the app has no
    notion of a saved place. Nothing is stored, and a failure is a named 502, so the field can say
    the lookup failed instead of a list that reads as no such place.
    """
    try:
        found = geocode.lookup(q)
    except geocode.LookupFailed as error:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, str(error)) from error
    return [
        PlaceLookupOut(
            name=place.name,
            region=place.region,
            country=place.country,
            latitude=place.latitude,
            longitude=place.longitude,
        )
        for place in found
    ]


@router.patch("/places/{place_id}", response_model=PlaceOut)
def correct_place(place_id: int, payload: PlacePatch, session: SessionDep) -> PlaceOut:
    """Correct a saved place: the library changes, and every race that uses it inherits the fix.

    A correction is a new capture, so the place drops back to `captured`; nothing here can claim
    the documents supplied the position. The short code stays as it was, because it is the name a
    chartplotter file already carries.
    """
    place = session.get(Place, place_id)
    if place is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"place {place_id} not found")
    name = " ".join(payload.name.split()) if payload.name is not None else place.name
    aliases = normalise_aliases(
        payload.aliases if payload.aliases is not None else place.aliases, name
    )
    _claim_names(session, place.venue, name, aliases, excluding=place.id)
    place.name = name
    place.aliases = aliases
    if payload.position is not None:
        try:
            point = parse_position(payload.position)
        except CoordinateRefusal as error:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT, f"position: {error}"
            ) from error
        place.latitude = point.latitude
        place.longitude = point.longitude
        place.method = "coordinate"
        place.status = "captured"
        place.precision_m = precision_m(point.latitude, payload.zoom or place.zoom)
    if payload.zoom is not None:
        place.zoom = payload.zoom
        place.precision_m = precision_m(place.latitude, payload.zoom)
    if payload.kind is not None:
        place.kind = payload.kind
    if payload.captured_by is not None:
        place.captured_by = payload.captured_by.strip() or place.captured_by
    session.flush()
    return _place_out(place)


@router.post(
    "/legs/{leg_id}/courses", response_model=CourseOut, status_code=status.HTTP_201_CREATED
)
def create_course(leg_id: int, payload: CourseIn, session: SessionDep) -> Course:
    """Add a course to a leg: the published one, or the one the crew confirmed on the map."""
    leg = _leg(session, leg_id)
    course = Course(
        kind=payload.kind,
        source_quote=payload.source_quote,
        marks=[
            Mark(
                name=mark.name,
                latitude=mark.latitude,
                longitude=mark.longitude,
                rounding=mark.rounding,
                position=mark.position,
            )
            for mark in payload.marks
        ],
    )
    leg.courses.append(course)
    session.flush()
    return course


@router.post(
    "/legs/{leg_id}/courses/import",
    response_model=CourseImportOut,
    status_code=status.HTTP_201_CREATED,
)
def import_course(leg_id: int, payload: SiNorImport, session: SessionDep) -> CourseImportOut:
    """Import one course from the SI/NOR contract, refusing anything that cannot be trusted.

    The published course is stored as `official` and the document verbatim beside it; a plan may
    not use it until `confirm` has turned the crew's placed marks into a `verified` course.
    """
    leg = _leg(session, leg_id)
    try:
        checked = draft(payload.document, payload.course_id)
    except IntakeRefusal as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)) from error
    course = Course(kind="official", source_quote=checked.course.description or None)
    for mark in checked.marks:
        stored = Mark(
            name=mark.name,
            latitude=mark.latitude,
            longitude=mark.longitude,
            rounding=mark.rounding,
            position=mark.position,
        )
        if mark.source_quote:
            stored.source = MarkSource(quote=mark.source_quote)
        course.marks.append(stored)
    leg.courses.append(course)
    session.add(
        CourseIntake(
            course=course,
            course_ref=checked.course.id,
            document=payload.document.model_dump(mode="json"),
        )
    )
    session.flush()
    # Every mark the document names travels back, placed or not: the workspace shows each quote
    # beside its row, and an unplaced mark's quote is how the crew finds it on the chart.
    named = sorted(checked.course.legs, key=lambda leg: leg.order)
    return CourseImportOut(
        course=CourseOut.model_validate(course),
        marks=[
            ImportedMarkOut(
                name=leg.mark.strip(),
                latitude=leg.lat,
                longitude=leg.lon,
                rounding=leg.rounding,
                source_quote=leg.source,
            )
            for leg in named
        ],
        unplaced=checked.unplaced,
        checks=checked.checks,
    )


def _intake_named(session: Session, course_id: int) -> dict[str, tuple[str, str]]:
    """The marks the imported document names: casefolded name -> (printed name, quote).

    This is the list the confirmation is checked against. It comes from the stored document, not
    from the course's mark rows, because an unplaced mark has no row at all.
    """
    row = session.scalar(select(CourseIntake).where(CourseIntake.course_id == course_id))
    if row is None:
        return {}
    document = SiNorDocument.model_validate(row.document)
    # The reference was chosen from this document when it was imported, so it is there.
    chosen = next(item for item in document.courses if item.id == row.course_ref)
    return {leg.mark.strip().casefold(): (leg.mark.strip(), leg.source) for leg in chosen.legs}


@router.post(
    "/courses/{course_id}/confirm", response_model=CourseOut, status_code=status.HTTP_201_CREATED
)
def confirm_course(course_id: int, payload: CourseConfirmIn, session: SessionDep) -> Course:
    """Turn an imported course into the crew's verified one, with every mark placed and rounded.

    The confirmed course is a new version, never an edit of the import: the audit trail is the
    version history, and the source document stays as it was received.
    """
    course = session.get(Course, course_id)
    if course is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"course {course_id} not found")
    if course.kind != "official":
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"course {course.id} is already {course.kind}; only an imported course is confirmed",
        )
    named = _intake_named(session, course.id)
    seen: set[str] = set()
    places: dict[int, Place] = {}
    for index, mark in enumerate(payload.marks):
        name = mark.name.strip()
        if not name:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT, f"marks[{index}].name: a mark needs a name"
            )
        if name.casefold() in seen:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT,
                f"marks[{index}].name: mark '{name}' appears more than once",
            )
        seen.add(name.casefold())
        if mark.rounding is None:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT,
                f"marks[{index}].rounding: mark '{name}' has no rounding side; resolve it before "
                "confirming",
            )
        if mark.place_id is not None and mark.place_id not in places:
            place = session.get(Place, mark.place_id)
            if place is None:
                raise HTTPException(
                    status.HTTP_404_NOT_FOUND,
                    f"marks[{index}].place_id: place {mark.place_id} not found",
                )
            places[mark.place_id] = place

    # The gate: every mark the document names is either placed or written down as unplaceable.
    # Without this a course could be confirmed with a mark silently missing, which is the guess
    # this workspace exists to prevent.
    for index, item in enumerate(payload.unplaceable):
        name = item.name.strip()
        key = name.casefold()
        if key not in named:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT,
                f"unplaceable[{index}].name: '{name}' is not a mark this document names",
            )
        if key in seen:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT,
                f"unplaceable[{index}].name: '{name}' is also placed; a mark is one or the other",
            )
        if not item.reason.strip():
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT,
                f"unplaceable[{index}].reason: say why '{name}' could not be placed",
            )
        seen.add(key)
    missing = [printed for key, (printed, _) in named.items() if key not in seen]
    if missing:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "these marks are neither placed nor declared unplaceable: "
            + ", ".join(sorted(missing)),
        )

    confirmed = Course(
        kind="verified", source_quote=course.source_quote, version=course.version + 1
    )
    links: list[tuple[Mark, Place, bool]] = []
    for position, mark in enumerate(payload.marks):
        stored = Mark(
            name=mark.name.strip(),
            latitude=mark.latitude,
            longitude=mark.longitude,
            rounding=mark.rounding,
            position=position,
        )
        quote = named.get(mark.name.strip().casefold(), ("", ""))[1]
        if quote:
            stored.source = MarkSource(quote=quote)
        place = places.get(mark.place_id) if mark.place_id is not None else None
        if place is not None:
            # The library keeps its position; the mark records that this race moved it, if it did.
            links.append(
                (
                    stored,
                    place,
                    round(place.latitude, 6) != round(mark.latitude, 6)
                    or round(place.longitude, 6) != round(mark.longitude, 6),
                )
            )
        confirmed.marks.append(stored)
    for item in payload.unplaceable:
        confirmed.unplaceable.append(
            CourseUnplaceable(name=item.name.strip(), reason=item.reason.strip())
        )
    course.leg.courses.append(confirmed)
    # Added once the course is in the session, so the link is written with its mark and place.
    for mark_row, place_row, override in links:
        session.add(MarkPlace(mark=mark_row, place=place_row, override=override))
    source = session.scalar(select(CourseIntake).where(CourseIntake.course_id == course.id))
    if source is not None:
        session.add(
            CourseIntake(course=confirmed, course_ref=source.course_ref, document=source.document)
        )
    session.flush()
    return confirmed


@router.post("/runs", response_model=RunOut, status_code=status.HTTP_201_CREATED)
def create_run(payload: RunIn, session: SessionDep) -> Run:
    """Save a named run, pinned to the boat, polar set and course it was planned from."""
    leg = _leg(session, payload.leg_id)
    boat = _boat(session, payload.boat_id)
    polars = _polars_for(session, payload.polar_set_id, boat)
    course = _course_for(session, payload.course_id, leg)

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
    return _run(session, run_id)


@router.delete("/runs/{run_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_run(run_id: int, session: SessionDep) -> Response:
    """Remove a saved run."""
    session.delete(_run(session, run_id))
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/runs/{run_id}/export", response_model=RunDocument)
def export_run(run_id: int, session: SessionDep) -> RunDocument:
    """Write a run out as a file: its name and the values it pinned, unchanged."""
    run = _run(session, run_id)
    return RunDocument(name=run.name, exported_at=datetime.now(UTC), pins=run.pins)


@router.post(
    "/legs/{leg_id}/runs/import",
    response_model=RunOut,
    status_code=status.HTTP_201_CREATED,
)
def import_run(leg_id: int, payload: RunDocument, session: SessionDep) -> Run:
    """Read a run back in beside the leg it is planned for, keeping its name and its pins."""
    leg = _leg(session, leg_id)
    run = Run(name=payload.name, leg=leg, pins=payload.pins)
    session.add(run)
    session.flush()
    return run


@router.get("/legs/{leg_id}/courses", response_model=list[CourseOut])
def list_courses(leg_id: int, session: SessionDep) -> list[Course]:
    """The courses of one leg, published and verified alike."""
    leg = _leg(session, leg_id)
    return list(leg.courses)


@router.delete("/courses/{course_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_course(course_id: int, session: SessionDep) -> Response:
    """Forget a stored course, unless a saved run still pins it.

    A run keeps its own snapshot of what it was planned from, so nothing would break; the refusal is
    about the record, not the arithmetic, and it names the plan so the crew can decide.
    """
    course = session.get(Course, course_id)
    if course is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "course: no course with that id")
    pinned = [
        run.name
        for run in session.scalars(select(Run).where(Run.leg_id == course.leg_id))
        if _pins_course(run, course_id)
    ]
    if pinned:
        raise HTTPException(
            status.HTTP_409_CONFLICT, f'course: the saved run "{pinned[0]}" still pins it'
        )
    session.delete(course)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def _pins_course(run: Run, course_id: int) -> bool:
    """Whether a saved run's snapshot names this course: the pins are a copy, not a link."""
    course = run.pins.get("course")
    return isinstance(course, dict) and course.get("id") == course_id


def _dimensions(boat: BoatProfile) -> str:
    """A boat's measurements as one line, naming only the ones the profile actually carries."""
    parts = [
        f"LOA {boat.loa_m:g} m" if boat.loa_m is not None else "",
        f"beam {boat.beam_m:g} m" if boat.beam_m is not None else "",
        f"draft {boat.draft_m:g} m" if boat.draft_m is not None else "",
    ]
    named = [part for part in parts if part]
    return ", ".join(named) if named else "no dimensions recorded"


def _default_plan_name(starts_at: datetime) -> str:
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


def _plan_window(
    starts_at: datetime, marks: list[tuple[str, float, float]]
) -> tuple[datetime, datetime]:
    """The hours a plan's own fetch covers, sized from the course it walks (SCRUM-891)."""
    distance = sum(
        distance_nm((left[1], left[2]), (right[1], right[2]))
        for left, right in zip(marks, marks[1:], strict=False)
    )
    hours = min(PLAN_MAX_HOURS, max(PLAN_MIN_HOURS, distance / PLAN_MIN_KNOTS + 1.0))
    return starts_at, starts_at + timedelta(hours=hours)


def _sampled_conditions(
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
    start, end = _plan_window(payload.starts_at, marks)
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


def _conditions_note(source: ConditionsSourceIn | None, per_leg: bool = False) -> str | None:
    """One sentence naming a plan's fetched conditions, or nothing when they were typed."""
    if source is None:
        return None
    resolution = f", {source.resolution_km:g} km" if source.resolution_km else ""
    detail = f" {source.detail}" if source.detail else ""
    sampling = " Each leg is sampled from the series at its own start time." if per_leg else ""
    return (
        f"conditions: {source.source} ({source.mode}{resolution}), retrieved "
        f"{format_time(source.retrieved_at)}.{detail}{sampling}"
    )


def _conditions_for(
    conditions: ConditionsIn, posted: ConditionsSeriesIn | None
) -> Conditions | ConditionsSeries:
    """One typed vector, or the posted series rebuilt into the type the evaluator and router walk.

    The plan and the route both take their conditions this way, so a series the client fetched
    cannot be sampled one way on the schedule and another way on the line beside it.
    """
    if posted is None:
        return Conditions(**conditions.model_dump())
    return conditions_series(
        [
            WindSample(at=sample.at, from_deg=sample.from_deg, knots=sample.knots)
            for sample in posted.wind
        ],
        [
            CurrentSample(at=sample.at, set_deg=sample.set_deg, drift_knots=sample.drift_knots)
            for sample in posted.current
        ],
    )


def _plan_for(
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
    leg = _leg(session, leg_id)
    boat = _boat(session, payload.boat_id)
    polars = _polars_for(session, payload.polar_set_id, boat)
    course = _course_for(session, payload.course_id, leg)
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
            conditions, reading, source, places = _sampled_conditions(
                payload, marks, service, boat.draft_m
            )
            per_leg = True
        else:
            if payload.conditions is None:
                raise ValueError("a conditions series needs the reading at the start with it")
            # A posted series is walked leg by leg; without one the plan holds the start reading.
            conditions = _conditions_for(payload.conditions, posted)
            reading = payload.conditions
            source = payload.conditions_source
            per_leg = posted is not None
        # No plan is refused for a sail the boat does not carry (SCRUM-976). The table the caller
        # wrote down is taken as written and the class default is taken whole; the inventory says
        # which sails the boat has, and a leg that flies one it lacks says so in its warnings.
        sails_on_board = [sail.name for sail in boat.sails]
        rules = supplied if supplied is not None else default_rules_for(sails_on_board)
        note = _conditions_note(source, per_leg)
        if payload.route:
            # The routed plan is the same `Plan` the fixed track is: the exports that take a
            # plan take this one unchanged, with the line the router found in each leg's points.
            # The walk's 5 s step is finer than the router's grid, and a step that short cannot
            # leave a cell, so the route gets the shortest step its grid can record (SCRUM-925).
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


@router.post("/legs/{leg_id}/plans", response_model=PlanOut)
def plan_leg(leg_id: int, payload: PlanIn, request: Request, session: SessionDep) -> Plan:
    """Plan one leg from a posted course and one wind and one current vector.

    The vectors may be typed or sampled from a fetched series; `conditions_source` carries the
    provenance back onto the sheet when they were fetched.

    Nothing is saved: the plan is a pure function of the course, the polar and the two vectors, so
    the same inputs give the same schedule. Saving arrives with the run page, which is where a
    person decides a plan is worth keeping.

    The per-address minute and the day's cap are counted by `WorkLimiter`, the middleware that wraps
    every route creating work (SCRUM-667), so this route admits nothing itself: a limit checked in
    each route is a limit the next route forgets.
    """
    return _plan_for(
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
    planning = _plan_for(
        session,
        leg_id,
        payload.request,
        request.app.state.limiter,
        request.app.state.conditions,
    )
    posted = payload.request
    saved = SavedPlan(
        leg=planning.leg,
        name=((payload.name or "").strip() or _default_plan_name(posted.starts_at))[:120],
        plan=plan_document(planning.plan),
        inputs={
            "pins": snapshot(boat=planning.boat, polars=planning.polars, course=planning.course),
            "starts_at": posted.starts_at.isoformat(),
            "conditions": planning.conditions.model_dump(mode="json"),
            "conditions_source": (
                None if planning.source is None else planning.source.model_dump(mode="json")
            ),
            "change_margin": posted.change_margin,
            "step_seconds": posted.step_seconds,
            "route": posted.route,
            "time_zone": planning.leg.event.time_zone,
            "course_name": planning.leg.name,
            "boat_dimensions": _dimensions(planning.boat),
            "marks": [
                {
                    "name": mark.name,
                    "latitude": mark.latitude,
                    "longitude": mark.longitude,
                    "rounding": mark.rounding,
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
    leg = _leg(session, leg_id)
    return [summary(saved) for saved in reversed(leg.saved_plans)]


@router.get("/saved-plans/{saved_id}", response_model=SavedPlanOut)
def read_saved_plan(saved_id: int, session: SessionDep) -> SavedPlan:
    """One saved plan: its frozen schedule and the inputs it was computed from."""
    return _saved_plan(session, saved_id)


@router.patch("/saved-plans/{saved_id}", response_model=SavedPlanOut)
def rename_saved_plan(saved_id: int, payload: SavedPlanPatch, session: SessionDep) -> SavedPlan:
    """Rename a saved plan; its numbers and its inputs do not move."""
    saved = _saved_plan(session, saved_id)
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
    session.delete(_saved_plan(session, saved_id))
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/saved-plans/{saved_id}/gpx", response_class=Response)
def export_saved_plan_gpx(saved_id: int, session: SessionDep) -> Response:
    """The saved plan as GPX, rendered from the stored numbers (SCRUM-839)."""
    saved = _saved_plan(session, saved_id)
    plan = plan_from_document(saved.plan)
    try:
        document = gpx_document(
            plan,
            mark_rows(saved.inputs),
            boat_name=str(saved.inputs["pins"]["boat"]["name"]),
            course_name=str(saved.inputs["course_name"]),
            change_margin=float(saved.inputs["change_margin"]),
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
    saved = _saved_plan(session, saved_id)
    return Response(
        content=csv_document(plan_from_document(saved.plan), mark_rows(saved.inputs)),
        media_type="text/csv; charset=utf-8",
        headers={"content-disposition": f'attachment; filename="saved-plan-{saved.id}.csv"'},
    )


@router.get("/saved-plans/{saved_id}/pdf", response_class=Response)
def export_saved_plan_pdf(saved_id: int, session: SessionDep) -> Response:
    """The saved plan as a printable sheet, carrying the provenance it was saved with."""
    saved = _saved_plan(session, saved_id)
    return Response(
        content=pdf_document(
            plan_from_document(saved.plan),
            mark_rows(saved.inputs),
            sheet_source(saved.inputs, generated_at=saved.created_at),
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
    planning = _plan_for(
        session, leg_id, payload, request.app.state.limiter, request.app.state.conditions
    )
    try:
        document = gpx_document(
            planning.plan,
            planning.marks,
            boat_name=planning.boat.name,
            course_name=planning.leg.name,
            change_margin=payload.change_margin,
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
    planning = _plan_for(
        session, leg_id, payload, request.app.state.limiter, request.app.state.conditions
    )
    source = PlanSource(
        boat_name=planning.boat.name,
        boat_dimensions=_dimensions(planning.boat),
        course_name=planning.leg.name,
        course_kind=planning.course.kind,
        course_version=planning.course.version,
        polar_name=planning.polars.name,
        polar_source=planning.polars.source,
        polar_confidence=planning.polars.confidence,
        wind_from_deg=planning.conditions.wind_from_deg,
        wind_knots=planning.conditions.wind_knots,
        current_set_deg=planning.conditions.current_set_deg,
        current_drift_knots=planning.conditions.current_drift_knots,
        time_zone=planning.leg.event.time_zone,
        change_margin=payload.change_margin,
        generated_at=datetime.now(UTC),
        rounding=tuple(mark.rounding for mark in planning.course.marks),
        conditions_source=(planning.source.source if planning.source is not None else None),
        conditions_mode=(planning.source.mode if planning.source is not None else None),
        conditions_detail=(planning.source.detail if planning.source is not None else None),
        conditions_retrieved_at=(
            planning.source.retrieved_at if planning.source is not None else None
        ),
        conditions_resolution_km=(
            planning.source.resolution_km if planning.source is not None else None
        ),
        conditions_per_leg=planning.per_leg,
    )
    return Response(
        content=pdf_document(planning.plan, planning.marks, source),
        media_type="application/pdf",
        headers={"content-disposition": f'attachment; filename="plan-leg-{leg_id}.pdf"'},
    )


@router.post("/legs/{leg_id}/plans.csv", response_class=Response)
def export_plan_csv(
    leg_id: int, payload: PlanIn, request: Request, session: SessionDep
) -> Response:
    """The same schedule as a CSV the cockpit can read, from the same evaluation as the JSON."""
    planning = _plan_for(
        session, leg_id, payload, request.app.state.limiter, request.app.state.conditions
    )
    return Response(
        content=csv_document(planning.plan, planning.marks),
        media_type="text/csv; charset=utf-8",
        headers={"content-disposition": f'attachment; filename="plan-leg-{leg_id}.csv"'},
    )
