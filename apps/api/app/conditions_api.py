"""The wind models and the conditions for a point and window (SCRUM-993)."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query, Request, status
from weather_core.providers.open_meteo import QuotaExceededError

from app.schemas import (
    ConditionsOut,
    CurrentOut,
    CurrentSampleOut,
    ForecastModelOut,
    ProvenanceOut,
    TideOut,
    TideSampleOut,
    WaveSampleOut,
    WavesOut,
    WindOut,
    WindSampleOut,
)
from app.weather import (
    ARCHIVE_START,
    FORECAST_HORIZON_DAYS,
    WIND_MODELS,
    ConditionsError,
    ConditionsService,
    Provenance,
)

router = APIRouter()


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
