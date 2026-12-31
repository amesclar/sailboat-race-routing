"""The weather grid: wind, current and waves over a chart box, one hour at a time (SCRUM-1488).

The Map screen needs weather across the visible chart, one location at a time is too many
requests. This module builds the recommended grid from the SCRUM-1188 and SCRUM-1189 spikes:

- wind at 80 px spacing on a 1440 x 820 chart, capped at 20 points per axis;
- waves at the coarser 160 px spacing, because the wave field's cell is 13.5 nm;
- current on the wind grid, blended from the CO-OPS stations within 20 nm of the grid box,
  up to eight stations, and costing no Open-Meteo calls.

The grid sits on a lattice anchored at 0, so two overlapping views ask the same coordinates and
the 30-minute payload cache answers the shared strip without a new upstream call. A point with no
reading stays empty and is named in the warnings: a zero is never stood in for missing weather.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from functools import partial

from app.weather_parse import (
    _planner_waves,
    _provenance,
    _wave_series,
    parse_wind,
    wind_model,
)
from app.weather_records import (
    STATION_RADIUS_NM,
    WAVE_MODEL,
    WIND_MODELS,
    ConditionsError,
    CurrentSample,
    Mode,
    ModeChoice,
    Model,
    Provenance,
    WaveSample,
    WindSample,
)
from app.weather_service import ConditionsService
from app.weather_sources import Source

# The reference chart window and spacing the spikes measured (SCRUM-1188, SCRUM-1189).
CHART_WIDTH_PX = 1440
CHART_HEIGHT_PX = 820
WIND_SPACING_PX = 80
WAVE_SPACING_PX = 160
MAX_GRID_DIM = 20
# A course box is drawn with a margin of one 2 nm cell around the course (owner, 2026-12-16).
COURSE_MARGIN_NM = 2.0
# The current grid blends every station within the radius of the box, up to this many.
GRID_MAX_STATIONS = 8
# A chunk of points that fails to fetch is halved until the covering points are found or the
# split budget is spent (SCRUM-1189); a point still failing stays empty and is named.
MAX_SPLIT_DEPTH = 4

_WIND_COLS = min(MAX_GRID_DIM, CHART_WIDTH_PX // WIND_SPACING_PX)
_WIND_ROWS = min(MAX_GRID_DIM, CHART_HEIGHT_PX // WIND_SPACING_PX)
_WAVE_COLS = min(MAX_GRID_DIM, CHART_WIDTH_PX // WAVE_SPACING_PX)
_WAVE_ROWS = min(MAX_GRID_DIM, CHART_HEIGHT_PX // WAVE_SPACING_PX)

Coordinate = tuple[float, float]


def _axis(low: float, high: float, wanted: int) -> tuple[float, ...]:
    """The lattice coordinates on one axis, anchored at 0 and covering [low, high].

    The step comes from `wanted` points across the span. Anchoring at 0 means a pan at the same
    zoom asks the same coordinates again, so the payload cache answers the shared strip.
    """
    step = (high - low) / (wanted - 1)
    first = math.ceil(low / step - 1e-9)
    last = math.floor(high / step + 1e-9)
    coords = tuple(round(k * step, 6) for k in range(first, last + 1))
    if not 2 <= len(coords) <= MAX_GRID_DIM:
        raise ConditionsError(
            f"the box {low:g} to {high:g} gives {len(coords)} grid points on one axis, "
            f"outside 2 to {MAX_GRID_DIM}"
        )
    return coords


def lattice(
    west: float, south: float, east: float, north: float, *, cols: int, rows: int
) -> tuple[Coordinate, ...]:
    """The grid's points in row-major order: north to south by row, west to east by column."""
    if cols < 2 or rows < 2:
        raise ConditionsError(f"a grid needs at least 2 columns and 2 rows, not {cols} x {rows}")
    xs = _axis(west, east, cols)
    ys = _axis(south, north, rows)
    return tuple((y, x) for y in reversed(ys) for x in xs)


def _check_box(west: float, south: float, east: float, north: float) -> None:
    """Refuse a box that is not on the chart or has no area, by name."""
    for name, value, bound in (
        ("west", west, 180.0),
        ("east", east, 180.0),
        ("south", south, 90.0),
        ("north", north, 90.0),
    ):
        if not math.isfinite(value) or abs(value) > bound:
            raise ConditionsError(f"the grid box {name} {value:g} is not on the chart")
    if west >= east:
        raise ConditionsError(f"the grid box west {west:g} must lie west of east {east:g}")
    if south >= north:
        raise ConditionsError(f"the grid box south {south:g} must lie south of north {north:g}")


def course_box(
    west: float, south: float, east: float, north: float
) -> tuple[float, float, float, float]:
    """A course box widened by the 2 nm margin on every side, in degrees."""
    _check_box(west, south, east, north)
    middle = math.radians((south + north) / 2.0)
    scale = max(math.cos(middle), 1e-6)
    dlat = COURSE_MARGIN_NM / 60.0
    dlon = COURSE_MARGIN_NM / (60.0 * scale)
    widened = (west - dlon, south - dlat, east + dlon, north + dlat)
    _check_box(*widened)
    return widened


@dataclass(frozen=True)
class WindSpot:
    """One wind grid point: where it is, and the hour's wind there when the model has one."""

    latitude: float
    longitude: float
    sample: WindSample | None


@dataclass(frozen=True)
class CurrentSpot:
    """One current grid point: where it is, and the station blend there when one reaches it."""

    latitude: float
    longitude: float
    sample: CurrentSample | None


@dataclass(frozen=True)
class WaveSpot:
    """One wave grid point: where it is, and the hour's wave there when the field has one."""

    latitude: float
    longitude: float
    sample: WaveSample | None


@dataclass(frozen=True)
class WeatherGrid:
    """The three weather layers over one box and hour, with their sources and warnings."""

    hour: datetime
    model: str
    mode: str
    cols: int
    rows: int
    wave_cols: int
    wave_rows: int
    wind: tuple[WindSpot, ...]
    current: tuple[CurrentSpot, ...]
    waves: tuple[WaveSpot, ...]
    wind_provenance: Provenance | None
    current_provenance: Provenance | None
    current_stations: tuple[str, ...]
    wave_provenance: Provenance | None
    warnings: tuple[str, ...]


class WeatherGridService:
    """One request's weather over a chart box: wind, current and waves at one whole hour."""

    def __init__(self, conditions: ConditionsService) -> None:
        self.conditions = conditions

    @property
    def source(self) -> Source:
        """The conditions source, which is also the grid's batch source."""
        return self.conditions.source

    def grid(
        self,
        west: float,
        south: float,
        east: float,
        north: float,
        hour: datetime,
        mode: ModeChoice = "auto",
        *,
        model: str | None = None,
        box: str = "chart",
    ) -> WeatherGrid:
        """Wind, current and waves over the box at `hour`, or a refusal naming the rule."""
        if box not in ("chart", "course"):
            raise ConditionsError(f"{box} is not a grid box kind; use chart or course")
        if box == "course":
            west, south, east, north = course_box(west, south, east, north)
        else:
            _check_box(west, south, east, north)
        if hour.tzinfo is None:
            raise ConditionsError("the hour must carry a timezone; times are compared in UTC")
        at = hour.astimezone(UTC)
        if at.minute or at.second or at.microsecond:
            raise ConditionsError(
                f"the hour {hour.isoformat()} is not a whole hour; ask for one on the hour"
            )
        now = self.conditions.clock()
        middle_lat = (south + north) / 2.0
        middle_lon = (west + east) / 2.0
        chosen, straddles, warnings = self.conditions.window(
            middle_lat, middle_lon, at, at + timedelta(hours=1), mode, now
        )
        if straddles:
            chosen = "forecast"
            warnings.append(
                f"the hour spans this moment ({now:%Y-%m-%d %H:%M} UTC): the grid reads the "
                "forecast's hour"
            )
        pick = wind_model(model)
        wind_points = lattice(west, south, east, north, cols=_WIND_COLS, rows=_WIND_ROWS)
        wave_points = lattice(west, south, east, north, cols=_WAVE_COLS, rows=_WAVE_ROWS)
        wind, wind_source, wind_model_id = self._wind_layer(
            wind_points, at, chosen, now, pick, warnings
        )
        current, current_source, stations = self._current_layer(wind_points, at, now, warnings)
        waves, wave_source = self._wave_layer(wave_points, at, chosen, now, warnings)
        return WeatherGrid(
            hour=at,
            model=wind_model_id,
            mode=chosen,
            cols=len({x for _, x in wind_points}),
            rows=len({y for y, _ in wind_points}),
            wave_cols=len({x for _, x in wave_points}),
            wave_rows=len({y for y, _ in wave_points}),
            wind=wind,
            current=current,
            waves=waves,
            wind_provenance=wind_source,
            current_provenance=current_source,
            current_stations=stations,
            wave_provenance=wave_source,
            warnings=tuple(warnings),
        )

    def _spread(
        self,
        fetch: Callable[[tuple[Coordinate, ...]], list[object | None]],
        points: tuple[Coordinate, ...],
        failures: list[str],
        depth: int = 0,
    ) -> list[object | None]:
        """Fetch a batch; a failed chunk is halved until its covered points are found.

        A chunk that still fails at the split limit, or a single point that fails, stays None:
        the point is left empty and the reason is kept for the warning, never filled with a guess.
        """
        try:
            return list(fetch(points))
        except ConditionsError as error:
            if len(points) <= 1 or depth >= MAX_SPLIT_DEPTH:
                failures.append(str(error))
                return [None] * len(points)
            middle = len(points) // 2
            return self._spread(fetch, points[:middle], failures, depth + 1) + self._spread(
                fetch, points[middle:], failures, depth + 1
            )

    def _wind_layer(
        self,
        points: tuple[Coordinate, ...],
        hour: datetime,
        chosen: Mode,
        now: datetime,
        pick: Model | None,
        warnings: list[str],
    ) -> tuple[tuple[WindSpot, ...], Provenance | None, str]:
        """The wind readings, the model that answered and its provenance block."""
        day = hour.date()
        models: tuple[Model, ...] = (pick,) if pick is not None else WIND_MODELS
        refused: list[str] = []
        for model in models:
            failures: list[str] = []
            payloads = self._spread(
                partial(self.source.wind_batch, model.id, start=day, end=day, mode=chosen),
                points,
                failures,
            )
            readings = [self._wind_at(payload, hour) for payload in payloads]
            if all(reading is None for reading in readings):
                reason = (
                    "; ".join(dict.fromkeys(failures))
                    if failures
                    else f"no reading at {hour:%Y-%m-%d %H:%M} UTC"
                )
                refused.append(f"{model.label}: {reason}")
                continue
            if refused and pick is None:
                warnings.append(f"wind fell back to {model.label} because {'; '.join(refused)}")
            missing = sum(1 for reading in readings if reading is None)
            if missing:
                first = _first_missing(points, readings)
                warnings.append(
                    f"{missing} of {len(points)} wind points have no reading at "
                    f"{hour:%Y-%m-%d %H:%M} UTC; the first is at {first[0]:g}, {first[1]:g}"
                )
            spots = tuple(
                WindSpot(latitude, longitude, reading)
                for (latitude, longitude), reading in zip(points, readings, strict=True)
            )
            provenance = (
                _provenance(model, chosen, now, warnings, chosen=True)
                if pick is not None
                else _provenance(model, chosen, now, warnings)
            )
            return spots, provenance, model.id
        reason = "; ".join(refused)
        if pick is not None:
            warnings.append(
                f"wind is not shown: {pick.label} cannot answer {hour:%Y-%m-%d %H:%M} UTC for "
                f"this grid ({reason})"
            )
        else:
            warnings.append(
                f"wind is not shown: no wind source answered {hour:%Y-%m-%d %H:%M} UTC "
                f"for this grid ({reason})"
            )
        spots = tuple(WindSpot(latitude, longitude, None) for latitude, longitude in points)
        return spots, None, (pick.id if pick is not None else WIND_MODELS[0].id)

    def _wind_at(self, payload: object | None, hour: datetime) -> WindSample | None:
        """The wind at `hour` from one point's day payload, or None when it has no reading."""
        if payload is None:
            return None
        try:
            samples = parse_wind(payload)
        except ConditionsError:
            return None
        for sample in samples:
            if sample.at == hour:
                return sample
        return None

    def _current_layer(
        self,
        points: tuple[Coordinate, ...],
        hour: datetime,
        now: datetime,
        warnings: list[str],
    ) -> tuple[tuple[CurrentSpot, ...], Provenance | None, tuple[str, ...]]:
        """The current grid from the stations within 20 nm of the box, blended by place."""
        places = self.conditions.place_current(
            points,
            hour,
            hour + timedelta(hours=1),
            max_stations=GRID_MAX_STATIONS,
            warnings=warnings,
        )
        readings = [places.at(latitude, longitude, hour) for latitude, longitude in points]
        stations = tuple(station.name for station, _ in places.places)
        spots = tuple(
            CurrentSpot(latitude, longitude, reading)
            for (latitude, longitude), reading in zip(points, readings, strict=True)
        )
        if not places.places:
            return spots, None, stations
        missing = sum(1 for reading in readings if reading is None)
        if missing:
            warnings.append(
                f"{missing} of {len(points)} current points lie outside every station's "
                f"{STATION_RADIUS_NM:g} nm radius and are left empty"
            )
        provenance = self.conditions.current_provenance(places, now)
        return spots, provenance, stations

    def _wave_layer(
        self,
        points: tuple[Coordinate, ...],
        hour: datetime,
        chosen: Mode,
        now: datetime,
        warnings: list[str],
    ) -> tuple[tuple[WaveSpot, ...], Provenance | None]:
        """The wave readings from the coarse marine field, or None readings named in warnings."""
        day = hour.date()
        failures: list[str] = []
        payloads = self._spread(
            partial(self.source.waves_batch, start=day, end=day), points, failures
        )
        readings: list[WaveSample | None] = []
        for payload in payloads:
            readings.append(self._wave_at(payload, hour))
        if all(reading is None for reading in readings):
            reason = (
                "; ".join(dict.fromkeys(failures))
                if failures
                else f"the wave field has no reading at {hour:%Y-%m-%d %H:%M} UTC for this grid"
            )
            warnings.append(f"waves are not shown: {reason}")
            spots = tuple(WaveSpot(latitude, longitude, None) for latitude, longitude in points)
            return spots, None
        missing = sum(1 for reading in readings if reading is None)
        if missing:
            first = _first_missing(points, readings)
            warnings.append(
                f"{missing} of {len(points)} wave points have no reading at "
                f"{hour:%Y-%m-%d %H:%M} UTC; the first is at {first[0]:g}, {first[1]:g}"
            )
        spots = tuple(
            WaveSpot(latitude, longitude, reading)
            for (latitude, longitude), reading in zip(points, readings, strict=True)
        )
        provenance = Provenance(
            source=WAVE_MODEL.label,
            mode=chosen,
            detail="a model wave field on a 0.25° grid, not a measurement at this spot",
            resolution_km=WAVE_MODEL.resolution_km,
            retrieved_at=now,
        )
        return spots, provenance

    def _wave_at(self, payload: object | None, hour: datetime) -> WaveSample | None:
        """The wave at `hour` from one point's day payload, or None when it has no reading."""
        if payload is None:
            return None
        try:
            series = _wave_series(payload)
        except ConditionsError:
            return None
        matching = tuple(sample for sample in series if sample.time == hour)
        if not matching:
            return None
        return _planner_waves(matching)[0]


def _first_missing(points: tuple[Coordinate, ...], readings: Sequence[object | None]) -> Coordinate:
    """The first point whose reading is missing, for the warning that names the gap."""
    gaps = [point for point, reading in zip(points, readings, strict=True) if reading is None]
    return gaps[0] if gaps else points[0]


__all__ = [
    "CHART_HEIGHT_PX",
    "CHART_WIDTH_PX",
    "COURSE_MARGIN_NM",
    "GRID_MAX_STATIONS",
    "MAX_GRID_DIM",
    "WAVE_SPACING_PX",
    "WIND_SPACING_PX",
    "Coordinate",
    "CurrentSpot",
    "WaveSpot",
    "WeatherGrid",
    "WeatherGridService",
    "WindSpot",
    "course_box",
    "lattice",
]
