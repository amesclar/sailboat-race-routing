"""Turning a source's payload into samples: the parsers, the joins and the provenance a reading
carries (SCRUM-996)."""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from datetime import UTC, date, datetime, timedelta

from weather_core.models.marine import CurrentSample as CoreCurrentSample
from weather_core.models.marine import WaveSample as CoreWaveSample
from weather_core.providers.currents import parse_currents as core_parse_currents
from weather_core.providers.marine import parse_wave_series
from weather_core.providers.tides import MLLW_DATUM

from app.weather_model import Tide
from app.weather_records import (
    ARCHIVE_START,
    FORECAST_HORIZON_DAYS,
    TIDE_RADIUS_NM,
    TIDE_STATIONS,
    WIND_MODELS,
    ConditionsError,
    CurrentSample,
    Mode,
    Model,
    Provenance,
    Station,
    TideSample,
    WaveSample,
    WindSample,
    _nearest,
)


def _object(value: object, what: str) -> dict[str, object]:
    """A JSON object, or a refusal naming what was not one."""
    if not isinstance(value, dict):
        raise ConditionsError(f"{what} is not an object")
    return {str(key): item for key, item in value.items()}


def _list(value: object, what: str) -> list[object]:
    """A JSON list, or a refusal naming what was not one."""
    if not isinstance(value, list):
        raise ConditionsError(f"{what} is not a list")
    return value


def _number(value: object, what: str) -> float:
    """A finite JSON number, or a number written as text, or a refusal naming the value."""
    if isinstance(value, str):
        try:
            number = float(value)
        except ValueError as error:
            raise ConditionsError(f"{what} is not a number: {value}") from error
    elif isinstance(value, bool) or not isinstance(value, int | float):
        raise ConditionsError(f"{what} is not a number: {value}")
    else:
        number = float(value)
    if not math.isfinite(number):
        raise ConditionsError(f"{what} is not finite: {value}")
    return number


def _text(value: object, what: str) -> str:
    """A JSON string, or a refusal naming what was not one."""
    if not isinstance(value, str):
        raise ConditionsError(f"{what} is not text: {value}")
    return value


def parse_wind(payload: object) -> tuple[WindSample, ...]:
    """Read Open-Meteo's hourly arrays, dropping hours the model left empty."""
    hourly = _object(_object(payload, "the wind response").get("hourly"), "hourly")
    times = _list(hourly.get("time"), "hourly.time")
    speeds = _list(hourly.get("wind_speed_10m"), "hourly.wind_speed_10m")
    directions = _list(hourly.get("wind_direction_10m"), "hourly.wind_direction_10m")
    samples: list[WindSample] = []
    for at, speed, direction in zip(times, speeds, directions, strict=False):
        if speed is None or direction is None:
            continue
        samples.append(
            WindSample(
                at=_utc(_text(at, "a wind time")),
                from_deg=round(_number(direction, f"the wind direction at {at}") % 360.0, 2),
                knots=round(_number(speed, f"the wind speed at {at}"), 2),
            )
        )
    if not samples:
        raise ConditionsError("the wind response has no usable hours")
    return tuple(samples)


def parse_currents(payload: object, station: Station) -> tuple[CurrentSample, ...]:
    """The shared CO-OPS reader, as the planner's own samples (SCRUM-693).

    Which stations exist, their depth bins, the 20 nm radius and the two-station blend stay here,
    because they are this application's policy. The payload walk, its refusals and the signed-axis
    reading are `weather_core`'s, so the planner keeps no second copy of them.
    """
    try:
        series: tuple[CoreCurrentSample, ...] = core_parse_currents(payload, station.id)
    except ValueError as error:
        raise ConditionsError(str(error)) from error
    return tuple(
        CurrentSample(at=sample.time, set_deg=sample.set_deg, drift_knots=sample.drift_knots)
        for sample in series
    )


def parse_tide(payload: object) -> tuple[TideSample, ...]:
    """Read CO-OPS tide predictions in feet and store metres, which is what the sheet prints."""
    body = _object(payload, "the tide response")
    records = _list(body.get("predictions"), "the tide predictions")
    samples: list[TideSample] = []
    for record in records:
        entry = _object(record, "a tide prediction")
        value = entry.get("v")
        if value in (None, ""):
            continue
        height = _number(value, f"the tide at {entry.get('t')}")
        samples.append(
            TideSample(
                at=_utc(_text(entry.get("t"), "a tide time")),
                height_m=round(height * 0.3048, 3),
                # CO-OPS publishes above MLLW; the height and its datum travel together (SCRUM-696).
                datum=MLLW_DATUM,
            )
        )
    if not samples:
        raise ConditionsError("the tide response has no usable hours")
    return tuple(samples)


def parse_waves(payload: object) -> tuple[WaveSample, ...]:
    """Read the marine model's hourly waves through the shared parser (SCRUM-696).

    The all-zero land verdict is no longer a refusal here: `wave_series_warning` is policy the
    service attaches to the response, so a genuinely calm cell and a land cell stay different
    code paths rather than one parser branch.
    """
    return _planner_waves(_wave_series(payload))


def _wave_series(payload: object) -> tuple[CoreWaveSample, ...]:
    """The package's samples; a payload with no usable hour is refused by name, as before."""
    try:
        series: tuple[CoreWaveSample, ...] = parse_wave_series(
            _object(payload, "the wave response")
        )
    except ValueError as error:
        raise ConditionsError(str(error)) from error
    return series


def _planner_waves(series: Sequence[CoreWaveSample]) -> tuple[WaveSample, ...]:
    """The package's sample shape as the planner's own, which the pop-up and the tests read."""
    return tuple(
        WaveSample(
            at=sample.time,
            height_m=sample.height_m,
            period_s=sample.period_s,
            direction_deg=sample.direction_deg,
        )
        for sample in series
    )


def _utc(text: str) -> datetime:
    """Read a source timestamp as UTC; both services are asked for GMT."""
    try:
        return datetime.fromisoformat(text.replace(" ", "T")).replace(tzinfo=UTC)
    except ValueError as error:
        raise ConditionsError(f"{text} is not a timestamp") from error


def _joined(before: Sequence[WindSample], after: Sequence[WindSample]) -> tuple[WindSample, ...]:
    """Two wind series as one: an hour appears once, and the series after the moment wins it."""
    hours: dict[datetime, WindSample] = {sample.at: sample for sample in before}
    hours.update({sample.at: sample for sample in after})
    return tuple(hours[at] for at in sorted(hours))


def _mode_for(start: datetime, end: datetime, now: datetime) -> Mode:
    """Which archive a window belongs to, for a window on one side of this moment.

    `report` splits a window that spans the moment before it asks this (SCRUM-924), so the answer
    here is the forecast for the part of a window that runs on from now.
    """
    if end <= now:
        if start.date() < ARCHIVE_START:
            raise ConditionsError(
                f"{start.date()} is before {ARCHIVE_START}, where the free archives begin"
            )
        return "archived"
    horizon = now + timedelta(days=FORECAST_HORIZON_DAYS)
    if end > horizon:
        raise ConditionsError(
            f"the window ends {end:%Y-%m-%d %H:%M} UTC, past the {FORECAST_HORIZON_DAYS}-day "
            f"forecast horizon ({horizon:%Y-%m-%d %H:%M} UTC); it is refused rather than "
            "approximated"
        )
    return "forecast"


def _hours(start: datetime, end: datetime) -> list[datetime]:
    """Every whole hour in the window, so a blended series has one sample per hour."""
    at = start.astimezone(UTC).replace(minute=0, second=0, microsecond=0)
    hours: list[datetime] = []
    while at <= end.astimezone(UTC):
        hours.append(at)
        at += timedelta(hours=1)
    return hours


def wind_model(model: str | None) -> Model | None:
    """The model a crew chose, or None for the planner's own chain; an unknown id is refused."""
    if model is None:
        return None
    for candidate in WIND_MODELS:
        if candidate.id == model:
            return candidate
    known = ", ".join(candidate.id for candidate in WIND_MODELS)
    raise ConditionsError(f"{model} is not a model this planner asks; it knows {known}")


def _provenance(
    model: Model, mode: Mode, now: datetime, warnings: list[str], *, chosen: bool = False
) -> Provenance:
    """The wind's provenance, including the one thing this interface cannot report."""
    detail = (
        "an archived model forecast — a reconstruction, not an observation of the wind"
        if mode == "archived"
        else "a model forecast, so the error grows with lead time"
    )
    if chosen:
        # The plan, its GPX and its sheet carry this sentence, so a reader sees that the model was
        # the crew's rather than the planner's own chain (SCRUM-842).
        detail = f"{detail}; the crew chose this model rather than the planner's own chain"
    warnings.append(
        f"{model.label} does not publish its model run or issue time through this interface; "
        "the retrieval time is recorded instead"
    )
    return Provenance(
        source=model.label,
        mode=mode,
        detail=detail,
        resolution_km=model.resolution_km,
        retrieved_at=now,
    )


def tide_for(
    fetch: Callable[[Station, date, date], object],
    latitude: float,
    longitude: float,
    start: datetime,
    end: datetime,
    now: datetime,
    warnings: list[str],
) -> Tide | None:
    """The nearest tide station's predictions, or nothing when there is none to name."""
    if not TIDE_STATIONS:
        return None
    distance, station = min(
        ((_nearest(candidate, latitude, longitude), candidate) for candidate in TIDE_STATIONS),
        key=lambda pair: pair[0],
    )
    if distance > TIDE_RADIUS_NM:
        warnings.append(
            f"tide is predicted at {station.name}, {distance:.0f} nm away; treat the height "
            "as a guide, not a local reading"
        )
    payload = fetch(station, start.date(), end.date())
    return Tide(
        station=station,
        datum=MLLW_DATUM,
        samples=parse_tide(payload),
        provenance=Provenance(
            source=f"NOAA CO-OPS tide predictions, {station.name}",
            mode="prediction",
            detail=("harmonic tide predictions above mean lower low water, not a measured level"),
            resolution_km=None,
            retrieved_at=now,
        ),
    )
