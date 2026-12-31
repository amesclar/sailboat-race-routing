"""The low records a conditions answer is made of: the models, the stations, the four kinds of
sample, and the readers of one sample in a series (SCRUM-996)."""

from __future__ import annotations

import bisect
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime
from typing import Literal, Protocol

from weather_core.vectors.blend import heading_and_speed, heading_components

from app import currents
from app.geo import distance_nm

# Open-Meteo serves 16 days of forecast and archives per-model output back to 2018-01-01: HRRR and
# GFS both answer from that day and return nothing earlier (SCRUM-688 checked 2017-12-31 against
# both). The endpoint accepts 2016-01-01 and ERA5's own series starts in 1940, but neither is a
# model this module asks, so the guard names the first day the archives it reads actually answer.
FORECAST_HORIZON_DAYS = 16
ARCHIVE_START = date(2018, 1, 1)

# One request answers at most a week: a race plan is a day, and a longer window is a mistake
# rather than a query the API should spend a hundred station calls on.
MAX_WINDOW_DAYS = 7

# Current is blended from the prediction stations inside this radius, nearest first, up to a cap
# that keeps one plan to a handful of station requests while still giving each pass its own water;
# tide comes from the nearest tide station, with a warning when it is far enough away that the
# height is a guide.
MAX_STATIONS = 2
STATION_RADIUS_NM = 20.0
TIDE_RADIUS_NM = 25.0

# How far a recorded request may sit from the point the recording was made at.
RECORDED_RADIUS_DEG = 0.5

# One upstream grid request carries at most this many locations, one request at a time: the
# value wind-map settled on after a URL with hundreds of coordinates was refused (SCRUM-1189).
GRID_REQUEST_MAX_POINTS = 150

OPEN_METEO_FORECAST = "https://api.open-meteo.com/v1/forecast"
OPEN_METEO_ARCHIVE = "https://historical-forecast-api.open-meteo.com/v1/forecast"
OPEN_METEO_MARINE = "https://marine-api.open-meteo.com/v1/marine"
COOPS = "https://api.tidesandcurrents.noaa.gov/api/prod/datagetter"
COOPS_APPLICATION = "sailboat_race_routing"

Mode = Literal["forecast", "archived"]
ModeChoice = Literal["auto", "forecast", "archived"]
ProvenanceMode = Literal["forecast", "archived", "prediction"]


class ConditionsError(ValueError):
    """A request the sources cannot answer honestly: the message is what the user is shown."""


class RecordingMiss(ConditionsError):
    """A recorded source was asked for hours or a place its recordings do not hold (SCRUM-910).

    It carries the days the recordings cover, so a caller that asked two models raises one short
    sentence instead of repeating the whole index once per model.
    """

    def __init__(self, message: str, days: str) -> None:
        super().__init__(message)
        self.days = days


@dataclass(frozen=True)
class Model:
    """A wind model as this application names it: what it covers, and how often it is refreshed.

    `update_hours` is how old the newest run can be, `horizon_hours` how far ahead the model
    forecasts — the two numbers a crew needs to judge whether a choice is the right one. A model
    that reaches the endpoint's own 16-day horizon leaves `horizon_hours` unset.
    """

    id: str
    label: str
    resolution_km: float
    area: str = ""
    update_hours: int = 6
    update_cycles_utc: tuple[int, ...] = (0, 6, 12, 18)
    horizon_hours: float | None = None


# HRRR is the 3 km model that resolves the passes; GFS is the 0.11° fallback that always exists.
# HRRR is still operational: the models NOAA retired on 2026-11-03 were the NAM, NAM Nest, HiresW
# (outside Guam), HREF and SREF, and RRFSv1 stood up in their place. HRRR's own retirement is tied
# to the later RRFSv2, which has no date, so the chain below stays HRRR then GFS (SCRUM-688, 718).
HRRR = Model(
    "ncep_hrrr_conus",
    "NOAA HRRR (3 km) via Open-Meteo",
    3.0,
    area="CONUS: the lower 48 states and the coastal waters around them",
    update_hours=1,
    update_cycles_utc=tuple(range(24)),
    # 18 h on its off-cycle runs and 48 h on the 00/06/12/18Z ones, which is the figure a crew can
    # plan on; a longer window is GFS's job rather than HRRR's.
    horizon_hours=48.0,
)
GFS = Model(
    "ncep_gfs_seamless",
    "NOAA GFS (0.11°) via Open-Meteo",
    13.0,
    area="global",
    update_hours=6,
)
# The models a crew may plan with, in the order the planner tries them when nobody chose
# (SCRUM-842). The chain and the list are the same tuple, so a model cannot be pickable and
# unsupported, or supported and absent from the list.
WIND_MODELS: tuple[Model, ...] = (HRRR, GFS)
# Waves are displayed, never planned with: the 0.25° grid has no sea cell inside the San Juans.
WAVE_MODEL = Model("ncep_gfswave025", "NOAA GFS Wave (0.25°) via Open-Meteo", 25.0)


class Positioned(Protocol):
    """Something at a latitude and longitude, which is all a distance needs."""

    @property
    def latitude(self) -> float: ...

    @property
    def longitude(self) -> float: ...


@dataclass(frozen=True)
class Station:
    """A CO-OPS prediction station: where it is, and the depth bin its predictions are given at."""

    id: str
    name: str
    latitude: float
    longitude: float
    bin: int


# Harmonic current-prediction stations, from the recorded CO-OPS table in
# `data/currents/stations.json` (read 2026-12-10), one per pass a race in this water uses: Deception
# Pass, Wasp Passage, Cattle Point twice, San Juan Channel, Turn Point, Haro Strait and Lime Kiln.
# CO-OPS publishes three bins per station, and the table lists only those (SCRUM-969): a bin the
# service does not serve is refused at fetch time. The bin here is the shallowest published one; a
# plan asks each station at the bin nearest the boat's own draft instead (SCRUM-958), which
# `place_current` does.
CURRENT_STATIONS: tuple[Station, ...] = tuple(
    Station(
        station.id,
        station.name,
        station.latitude,
        station.longitude,
        station.bin_for(None).number,
    )
    for station in currents.load().stations
)

# Friday Harbor is the only tide station inside the San Juans; a distant station is warned about
# rather than silently used.
TIDE_STATIONS: tuple[Station, ...] = (Station("9449880", "Friday Harbor", 48.5465, -123.0066, 0),)


@dataclass(frozen=True)
class Provenance:
    """Where a series came from: the source, the mode, the resolution and the copy's age."""

    source: str
    mode: ProvenanceMode
    detail: str
    resolution_km: float | None
    retrieved_at: datetime
    model_run_at: datetime | None = None

    def age_hours(self, now: datetime) -> float:
        """How long ago this copy was retrieved — the number a reader uses to judge staleness."""
        return round((now - self.retrieved_at).total_seconds() / 3600.0, 2)


@dataclass(frozen=True)
class WindSample:
    """One hour of wind: the direction it blows from, and its speed."""

    at: datetime
    from_deg: float
    knots: float


@dataclass(frozen=True)
class CurrentSample:
    """One hour of current: the direction it sets towards, and its drift."""

    at: datetime
    set_deg: float
    drift_knots: float


@dataclass(frozen=True)
class WaveSample:
    """One hour of waves: height, period and the direction they come from."""

    at: datetime
    height_m: float
    period_s: float | None
    direction_deg: float | None


@dataclass(frozen=True)
class TideSample:
    """One hour of predicted water level above the datum its provider reports, in metres."""

    at: datetime
    height_m: float
    datum: str


def _bracket[SampleT: (WindSample, CurrentSample)](
    samples: Sequence[SampleT], at: datetime
) -> tuple[SampleT, SampleT, float]:
    """The two samples around `at` and how far between them it lies, holding the nearest end."""
    ordered = sorted(samples, key=lambda sample: sample.at)
    if at <= ordered[0].at:
        return ordered[0], ordered[0], 0.0
    if at >= ordered[-1].at:
        return ordered[-1], ordered[-1], 0.0
    position = bisect.bisect_right([sample.at for sample in ordered], at)
    before, after = ordered[position - 1], ordered[position]
    span = (after.at - before.at).total_seconds()
    weight = 0.0 if span == 0 else (at - before.at).total_seconds() / span
    return before, after, weight


def _wind_at(samples: Sequence[WindSample], at: datetime) -> WindSample:
    """Wind at a moment: linear in speed, and in direction read the short way round the compass."""
    before, after, weight = _bracket(samples, at)
    turn = ((after.from_deg - before.from_deg + 180.0) % 360.0) - 180.0
    return WindSample(
        at=at,
        from_deg=round((before.from_deg + turn * weight) % 360.0, 2),
        knots=round(before.knots + (after.knots - before.knots) * weight, 2),
    )


def _current_at(samples: Sequence[CurrentSample], at: datetime) -> CurrentSample:
    """Current at a moment, interpolated as a vector so a tide turning north is not a 180° jump."""
    before, after, weight = _bracket(samples, at)
    before_east, before_north = _vector(before)
    after_east, after_north = _vector(after)
    return _from_vector(
        before_east + (after_east - before_east) * weight,
        before_north + (after_north - before_north) * weight,
        at,
    )


def _vector(sample: CurrentSample) -> tuple[float, float]:
    """A set and drift as east and north components, the way two stations are combined."""
    east, north = heading_components(sample.drift_knots, sample.set_deg)
    return east, north


def _from_vector(east: float, north: float, at: datetime) -> CurrentSample:
    """East and north components back to a set and drift, through the shared vector maths."""
    speed, heading = heading_and_speed(east, north)
    return CurrentSample(at=at, set_deg=round(heading, 2), drift_knots=round(speed, 2))


def _nearest(station: Positioned, latitude: float, longitude: float) -> float:
    """How far a station is from the point being planned, in nautical miles.

    Taken as a `Positioned` rather than a `Station`, because the recorded table's stations and the
    ones a request carries are different types with the same two coordinates.
    """
    return distance_nm((latitude, longitude), (station.latitude, station.longitude))
