"""Wind, current and tide from free public sources, each value carrying its provenance.

SCRUM-603. The planner used to take one hand-entered wind and one hand-entered current, and the
printed plan had to admit there was no source behind them. This module fetches instead, and the
rule it enforces everywhere is the one the sheet needs: **a number is never shown without where it
came from, whether it is a forecast or an archive, how old the copy is, and what resolution the
model behind it has.**

Three decisions are worth stating here, because they are the honest answer rather than the easy one:

  - **Wind is a model, so it is called a model.** NOAA's HRRR (3 km) is the best free wind over the
    Salish Sea, and GFS (0.11°) is the fallback when HRRR has no output. Neither measures the wind
    on the water, so an archived HRRR hour is labelled `archived` — an archived forecast — and never
    `measured`. A past race therefore gets the best available reconstruction, not a claim that
    somebody stood on the committee boat with an anemometer.
  - **Current and tide are predictions, not observations.** NOAA CO-OPS publishes harmonic
    predictions for the passes (Turn Point, Haro Strait, San Juan Channel, Wasp Passage, South Haro
    Strait, Deception Pass and Cattle Point); they are labelled `prediction` and the set is the
    station's published mean flood or ebb direction, not an instantaneous one. The stations within
    20 nm of each point are blended as vectors, because two currents are not two numbers, and the
    blend is read by place as well as by hour (SCRUM-958): a plan samples Wasp Passage from Wasp
    Passage's station and Deception Pass from Deception Pass's, not one vector for the course.
  - **A date outside what a source can answer is refused by name.** Beyond the forecast horizon, or
    before the archive begins, the answer is a sentence naming the window, never a nearest guess.

The same parsing path serves the live sources and the recordings committed under
`fixtures/weather/`: a recording is the source payload with a date and a place on it, so an offline
stack and the tests exercise the code a live request runs.
"""

from __future__ import annotations

import asyncio
import bisect
import json
import math
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field, replace
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Literal, Protocol

import httpx
from weather_core.client import WeatherClient
from weather_core.models.marine import CurrentSample as CoreCurrentSample
from weather_core.models.marine import WaveSample as CoreWaveSample
from weather_core.policy.models import ModelCatalogue, ModelMetadata
from weather_core.profile import Messages, Profile
from weather_core.providers.currents import parse_currents as core_parse_currents
from weather_core.providers.marine import parse_wave_series, wave_series_warning
from weather_core.providers.open_meteo import QuotaExceededError, forecast_params
from weather_core.providers.tides import MLLW_DATUM
from weather_core.transport.http import close_client
from weather_core.vectors.blend import heading_and_speed, heading_components

from app import currents
from app.evaluate import Conditions as PlanConditions
from app.evaluate import distance_nm
from app.weather_cache import WeatherCache
from app.weather_usage import UpstreamUsage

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


@dataclass(frozen=True)
class Wind:
    """A wind series with its provenance."""

    provenance: Provenance
    samples: tuple[WindSample, ...]


@dataclass(frozen=True)
class Current:
    """A current series, blended across stations, with the stations named.

    `places` is the same stations kept as a field, so a plan can ask for the current at each point
    it sails rather than at the one the series was fetched for (SCRUM-958).
    """

    provenance: Provenance
    samples: tuple[CurrentSample, ...]
    stations: tuple[str, ...]
    places: PlaceCurrent | None = None


@dataclass(frozen=True)
class PlaceCurrent:
    """The stations a course can reach, and the current they give at any place and moment.

    SCRUM-958. `samples` on a `Current` is one point's series; this is the field behind it: each
    station the course comes near, its own series, and a blend weighted by distance for whichever
    point is asked. A point no station reaches answers `None`, so the caller can say so rather than
    hold a vector from somewhere else.
    """

    places: tuple[tuple[Station, tuple[CurrentSample, ...]], ...]
    radius_nm: float

    def near(
        self, latitude: float, longitude: float
    ) -> tuple[tuple[float, Station, tuple[CurrentSample, ...]], ...]:
        """The stations within the radius of this place, nearest first, each with its distance."""
        ranked = sorted(
            (
                (_nearest(station, latitude, longitude), station, samples)
                for station, samples in self.places
            ),
            key=lambda pair: pair[0],
        )
        return tuple(pair for pair in ranked if pair[0] <= self.radius_nm)

    def at(self, latitude: float, longitude: float, moment: datetime) -> CurrentSample | None:
        """The distance-weighted blend of the nearest stations, or `None` outside them all."""
        near = self.near(latitude, longitude)
        if not near:
            return None
        east = north = weight_total = 0.0
        for distance, _, samples in near:
            sample = _current_at(samples, moment)
            weight = 1.0 / max(distance, 0.1)
            sample_east, sample_north = _vector(sample)
            east += sample_east * weight
            north += sample_north * weight
            weight_total += weight
        return _from_vector(east / weight_total, north / weight_total, moment)

    def describe(self) -> str:
        """What the blend covers, in the words a plan carries about its current."""
        return (
            f"current: the CO-OPS prediction stations within {self.radius_nm:g} nm of each point, "
            "blended as vectors at the hour the boat is there, each at the bin nearest the boat's "
            "draft"
        )


@dataclass(frozen=True)
class Waves:
    """A wave series, shown for reference and never used to plan."""

    provenance: Provenance
    samples: tuple[WaveSample, ...]


@dataclass(frozen=True)
class Tide:
    """A predicted water-level series at one station."""

    station: Station
    datum: str
    samples: tuple[TideSample, ...]
    provenance: Provenance


@dataclass(frozen=True)
class Conditions:
    """Everything one request asked for, with every reason not to trust it."""

    latitude: float
    longitude: float
    start: datetime
    end: datetime
    wind: Wind
    current: Current
    tide: Tide | None
    waves: Waves | None
    warnings: tuple[str, ...]


@dataclass(frozen=True)
class ConditionsSeries:
    """The fetched wind and current series a plan walks, sampled at each leg's start time.

    A plan used to be walked on one reading for the whole course. Read leg by leg instead, the
    series is sampled where the boat actually is, so a forecast that builds or backs between marks
    shows up in the schedule rather than being averaged away at the gun.
    """

    wind: tuple[WindSample, ...]
    current: tuple[CurrentSample, ...]

    def covers(self, moment: datetime) -> bool:
        """Whether a moment is inside both series, where reading it is interpolation, not a hold."""
        return (
            self.wind[0].at <= moment <= self.wind[-1].at
            and self.current[0].at <= moment <= self.current[-1].at
        )

    def at(self, moment: datetime) -> PlanConditions:
        """The wind and current at a moment, read the way the sources themselves are read."""
        wind = _wind_at(self.wind, moment)
        current = _current_at(self.current, moment)
        return PlanConditions(
            wind_from_deg=wind.from_deg,
            wind_knots=wind.knots,
            current_set_deg=current.set_deg,
            current_drift_knots=current.drift_knots,
        )


def conditions_series(
    wind: Sequence[WindSample], current: Sequence[CurrentSample]
) -> ConditionsSeries:
    """Order a posted series so its ends are its earliest and latest hours.

    These samples arrive from a client rather than from a parser, so they are sorted here rather
    than trusted: `covers` reads the first and last element to decide whether an hour is inside.
    """
    if not wind or not current:
        raise ConditionsError("a conditions series needs at least one wind and one current sample")
    samples: list[WindSample | CurrentSample] = [*wind, *current]
    for sample in samples:
        if sample.at.tzinfo is None:
            raise ConditionsError("series times must carry a timezone; times are compared in UTC")
    return ConditionsSeries(
        wind=tuple(sorted(wind, key=lambda sample: sample.at)),
        current=tuple(sorted(current, key=lambda sample: sample.at)),
    )


class Source(Protocol):
    """The three payloads the planner needs, from a live service or a recording."""

    def wind(
        self, model: str, latitude: float, longitude: float, start: date, end: date, mode: Mode
    ) -> object:
        """The hourly wind payload for one model over one window."""

    def current(self, station: Station, start: date, end: date) -> object:
        """The hourly current-prediction payload for one station over one window."""

    def tide(self, station: Station, start: date, end: date) -> object:
        """The hourly water-level prediction payload for one station over one window."""

    def waves(self, latitude: float, longitude: float, start: date, end: date) -> object:
        """The hourly wave payload for one point over one window."""


@dataclass(frozen=True)
class RecordedSource:
    """The sources as recorded for one place and window, for an offline stack and the tests.

    A recording is not a stub: it is the payload the live service returned, with the request that
    produced it written beside it. A request outside what was recorded is refused with the window
    the recording does cover, so an offline run cannot answer a question it has no data for.
    """

    directory: Path

    def _index(self) -> list[dict[str, object]]:
        path = self.directory / "index.json"
        try:
            loaded = _object(json.loads(path.read_text()), f"the recording index at {path}")
        except FileNotFoundError as error:
            raise ConditionsError(f"no weather recording at {path}") from error
        return [
            _object(record, f"a recording in {path}")
            for record in _list(loaded.get("recordings"), f"{path}: recordings")
        ]

    def _covers(self, record: dict[str, object], start: date, end: date) -> bool:
        return date.fromisoformat(_text(record.get("start"), "start")) <= start and end <= (
            date.fromisoformat(_text(record.get("end"), "end"))
        )

    def _payload(self, kind: str, detail: str, start: date, end: date) -> object:
        for record in self._index():
            if (
                record.get("kind") == kind
                and record.get("detail") == detail
                and self._covers(record, start, end)
            ):
                path = self.directory / _text(record.get("file"), "file")
                try:
                    return json.loads(path.read_text())
                except FileNotFoundError as error:
                    raise ConditionsError(f"recording {path.name} is missing") from error
        raise ConditionsError(
            f"the offline recording has no {kind} for {detail} over {start}–{end}; "
            f"it covers {self._covered()}"
        )

    def days_covered(self) -> str:
        """The days this recording holds, once each: what a refusal outside them names."""
        spans = sorted({f"{record.get('start')}–{record.get('end')}" for record in self._index()})
        return ", ".join(spans) if spans else "nothing"

    def _covered(self) -> str:
        spans = sorted(
            {
                f"{record.get('start')}–{record.get('end')} "
                f"({record.get('kind')} {record.get('detail')})"
                for record in self._index()
            }
        )
        return ", ".join(spans) if spans else "nothing"

    def wind(
        self, model: str, latitude: float, longitude: float, start: date, end: date, mode: Mode
    ) -> object:
        """A recorded wind payload, matching the model, the dates and the place."""
        for record in self._index():
            if record.get("kind") != "wind" or record.get("detail") != model:
                continue
            if not self._covers(record, start, end):
                continue
            near = abs(latitude - _number(record.get("latitude"), "latitude")) <= (
                RECORDED_RADIUS_DEG
            ) and abs(longitude - _number(record.get("longitude"), "longitude")) <= (
                RECORDED_RADIUS_DEG
            )
            if not near:
                continue
            path = self.directory / _text(record.get("file"), "file")
            return json.loads(path.read_text())
        raise RecordingMiss(
            f"the offline recording has no wind for {model} at {latitude}, {longitude} over "
            f"{start}–{end}; it covers {self.days_covered()}",
            self.days_covered(),
        )

    def current(self, station: Station, start: date, end: date) -> object:
        """A recorded current payload for one station."""
        return self._payload("current", station.id, start, end)

    def tide(self, station: Station, start: date, end: date) -> object:
        """A recorded water-level payload for one station."""
        return self._payload("tide", station.id, start, end)

    def waves(self, latitude: float, longitude: float, start: date, end: date) -> object:
        """A recorded wave payload for the recorded point, or a refusal naming the window."""
        for record in self._index():
            if record.get("kind") != "waves":
                continue
            if not self._covers(record, start, end):
                continue
            return json.loads((self.directory / _text(record.get("file"), "file")).read_text())
        raise ConditionsError(
            f"the offline recording has no waves at {latitude}, {longitude} over {start}–{end}; "
            f"it covers {self._covered()}"
        )


class Transport(Protocol):
    """One JSON document for a URL and its query, with the transport's retry policy behind it."""

    def __call__(
        self, url: str, params: dict[str, object], *, timeout: float | None = None
    ) -> object: ...


class PackageTransport:
    """The shared package's HTTP and retry path, for the planner's synchronous callers.

    The package client is a coroutine; each call runs it on its own loop and closes the loop's
    pooled client afterwards, because a sync route may arrive on any worker thread and a client
    left open would leak its connections. Retry, timeouts and the quota meaning stay the
    package's. The usage recorder rides its `on_response` hook; CO-OPS answers carry no cost
    header, so they add zero.
    """

    def __init__(self, usage: UpstreamUsage | None = None, *, timeout: float = 30.0) -> None:
        # Built from the same tuple the choice and the chain read, so a cadence is written once.
        catalogue = ModelCatalogue(
            {
                model.id: ModelMetadata(
                    update_hours=model.update_hours,
                    update_cycles_utc=model.update_cycles_utc,
                    horizon_hours=FORECAST_HORIZON_DAYS * 24,
                )
                for model in WIND_MODELS
            },
            default_model=GFS.id,
        )
        profile = Profile(
            forecast_url=OPEN_METEO_FORECAST,
            marine_url=OPEN_METEO_MARINE,
            elevation_url=OPEN_METEO_FORECAST,
            catalogue=catalogue,
            retries=2,
            messages=Messages(quota="Open-Meteo request limit reached"),
            on_response=usage.record if usage is not None else None,
        )
        self.timeout = timeout
        self._client = WeatherClient(profile)

    def __call__(
        self, url: str, params: dict[str, object], *, timeout: float | None = None
    ) -> object:
        async def fetch() -> object:
            try:
                return await self._client.get_json(
                    url,
                    params,
                    timeout=self.timeout if timeout is None else timeout,
                    label="conditions",
                )
            finally:
                await close_client()

        try:
            return asyncio.run(fetch())
        except QuotaExceededError:
            # A spent quota is a named 503 at the route, not a generic transport sentence.
            raise
        except httpx.HTTPError as error:
            raise ConditionsError(f"could not read {url}: {error}") from error


@dataclass(frozen=True)
class LiveSource:
    """The real services: Open-Meteo for wind, CO-OPS for current and tide."""

    transport: Transport = field(default_factory=PackageTransport)

    def wind(
        self, model: str, latitude: float, longitude: float, start: date, end: date, mode: Mode
    ) -> object:
        """Ask Open-Meteo for hourly wind; the archive and the forecast share one response shape."""
        base = OPEN_METEO_ARCHIVE if mode == "archived" else OPEN_METEO_FORECAST
        return self.transport(
            base,
            {
                **forecast_params(model),
                "latitude": latitude,
                "longitude": longitude,
                "start_date": start.isoformat(),
                "end_date": end.isoformat(),
                "hourly": "wind_speed_10m,wind_direction_10m",
                "timezone": "UTC",
            },
        )

    def current(self, station: Station, start: date, end: date) -> object:
        """Ask CO-OPS for hourly harmonic current predictions at one station."""
        return self.transport(
            COOPS,
            {
                "product": "currents_predictions",
                "application": COOPS_APPLICATION,
                "begin_date": f"{start:%Y%m%d}",
                "end_date": f"{end:%Y%m%d}",
                "station": station.id,
                "time_zone": "gmt",
                "units": "english",
                "interval": 60,
                "bin": station.bin,
                "format": "json",
            },
        )

    def tide(self, station: Station, start: date, end: date) -> object:
        """Ask CO-OPS for hourly tide predictions at one station, above MLLW."""
        return self.transport(
            COOPS,
            {
                "product": "predictions",
                "application": COOPS_APPLICATION,
                "begin_date": f"{start:%Y%m%d}",
                "end_date": f"{end:%Y%m%d}",
                "station": station.id,
                "time_zone": "gmt",
                "units": "english",
                "interval": 60,
                "datum": "MLLW",
                "format": "json",
            },
        )

    def waves(self, latitude: float, longitude: float, start: date, end: date) -> object:
        """Ask the marine API for hourly waves; the grid is coarse, so the answer may be empty."""
        return self.transport(
            OPEN_METEO_MARINE,
            {
                "latitude": latitude,
                "longitude": longitude,
                "start_date": start.isoformat(),
                "end_date": end.isoformat(),
                "hourly": "wave_height,wave_period,wave_direction",
                "timezone": "UTC",
                "models": WAVE_MODEL.id,
            },
        )


@dataclass(frozen=True)
class CachedSource:
    """One upstream answer per exact question, from the planner's SQLite payload cache.

    The key is the source's own question: the kind, the model or station, the unrounded point,
    the two dates and the mode. A second identical plan inside the TTL therefore costs no
    upstream call, while a neighbouring route node remains a different question.
    """

    source: Source
    cache: WeatherCache
    clock: Callable[[], float] = time.time

    def _load(
        self,
        kind: str,
        detail: str,
        latitude: float,
        longitude: float,
        start: date,
        end: date,
        mode: str,
        load: Callable[[], object],
    ) -> object:
        entry = self.cache.entry(
            kind=kind,
            detail=detail,
            latitude=latitude,
            longitude=longitude,
            start=start.isoformat(),
            end=end.isoformat(),
            mode=mode,
        )
        cached = entry.get(self.clock())
        if cached is not None:
            return cached.payload
        payload = load()
        if isinstance(payload, dict):
            entry.put(payload, self.clock())
        return payload

    def wind(
        self, model: str, latitude: float, longitude: float, start: date, end: date, mode: Mode
    ) -> object:
        return self._load(
            "wind",
            model,
            latitude,
            longitude,
            start,
            end,
            mode,
            lambda: self.source.wind(model, latitude, longitude, start, end, mode),
        )

    def current(self, station: Station, start: date, end: date) -> object:
        return self._load(
            "current",
            station.id,
            station.latitude,
            station.longitude,
            start,
            end,
            "prediction",
            lambda: self.source.current(station, start, end),
        )

    def tide(self, station: Station, start: date, end: date) -> object:
        return self._load(
            "tide",
            station.id,
            station.latitude,
            station.longitude,
            start,
            end,
            "prediction",
            lambda: self.source.tide(station, start, end),
        )

    def waves(self, latitude: float, longitude: float, start: date, end: date) -> object:
        return self._load(
            "waves",
            WAVE_MODEL.id,
            latitude,
            longitude,
            start,
            end,
            "auto",
            lambda: self.source.waves(latitude, longitude, start, end),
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


@dataclass(frozen=True)
class ConditionsService:
    """Fetch conditions for one point and window, or refuse with the reason."""

    source: Source
    clock: Callable[[], datetime] = lambda: datetime.now(UTC)

    def report(
        self,
        latitude: float,
        longitude: float,
        start: datetime,
        end: datetime,
        mode: ModeChoice = "auto",
        *,
        model: str | None = None,
        points: Sequence[tuple[float, float]] | None = None,
        draft_m: float | None = None,
    ) -> Conditions:
        """Wind, current and tide for a point and a window, each with its provenance.

        `model` is a wind model the crew chose (SCRUM-842). Left out, the planner asks HRRR and
        then GFS; given, only that model is asked, and a refusal names it instead of answering
        with a forecast nobody picked.

        `points` are the places the current must answer at — a course's marks — so one plan fetches
        the stations near all of them once (SCRUM-958); left out, the answer is sampled at the
        point being reported. `draft_m` picks the depth bin each station is read at.
        """
        now = self.clock()
        if not -90 <= latitude <= 90 or not -180 <= longitude <= 180:
            raise ConditionsError(f"{latitude}, {longitude} is not a point on earth")
        if start.tzinfo is None or end.tzinfo is None:
            raise ConditionsError("the window must carry a timezone; times are compared in UTC")
        if end <= start:
            raise ConditionsError("the window must end after it starts")
        if end - start > timedelta(days=MAX_WINDOW_DAYS):
            raise ConditionsError(f"one request covers at most {MAX_WINDOW_DAYS} days")
        # A plan starts now, and a window that runs on from now lies in two series: the hours up
        # to the moment come from the archive and the rest from the forecast. Asking one series for
        # both refused the window a fresh page always asks for (SCRUM-924).
        straddles = mode == "auto" and start <= now < end
        chosen: Mode = "forecast"
        if not straddles:
            chosen = mode if mode != "auto" else _mode_for(start, end, now)
            if chosen == "archived" and end > now:
                raise ConditionsError("an archived request cannot end in the future")
            if chosen == "forecast" and start <= now:
                raise ConditionsError("a forecast request cannot start in the past")

        warnings: list[str] = []
        if straddles:
            warnings.append(
                f"the window spans this moment ({now:%Y-%m-%d %H:%M} UTC): its wind before that "
                "hour is the archive's reconstruction and its wind after it is the forecast, so "
                "the two halves come from different runs of the model"
            )
        pick = wind_model(model)
        wind = (
            self._wind_split(latitude, longitude, start, end, now, warnings, pick)
            if straddles
            else self._wind(latitude, longitude, start, end, chosen, now, warnings, pick)
        )
        current = self._current(
            latitude,
            longitude,
            start,
            end,
            now,
            warnings,
            points=points or ((latitude, longitude),),
            draft_m=draft_m,
        )
        tide = self._tide(latitude, longitude, start, end, now, warnings)
        waves = self._waves(latitude, longitude, start, end, chosen, now, warnings)
        return Conditions(
            latitude=latitude,
            longitude=longitude,
            start=start,
            end=end,
            wind=wind,
            current=current,
            tide=tide,
            waves=waves,
            warnings=tuple(warnings),
        )

    def _wind(
        self,
        latitude: float,
        longitude: float,
        start: datetime,
        end: datetime,
        mode: Mode,
        now: datetime,
        warnings: list[str],
        choice: Model | None = None,
    ) -> Wind:
        """The crew's model alone, or HRRR then GFS with a warning when the planner falls back."""
        if choice is not None:
            return self._chosen(choice, latitude, longitude, start, end, mode, now, warnings)
        refused: list[str] = []
        errors: list[ConditionsError] = []
        for model in WIND_MODELS:
            try:
                payload = self.source.wind(
                    model.id, latitude, longitude, start.date(), end.date(), mode
                )
                samples = parse_wind(payload)
            except ConditionsError as error:
                errors.append(error)
                refused.append(f"{model.label}: {error}")
                continue
            if refused:
                warnings.append(f"wind fell back to {model.label} because {'; '.join(refused)}")
            return Wind(provenance=_provenance(model, mode, now, warnings), samples=samples)
        # Every model missed the same recording, so the answer is the coverage, once, rather than
        # each model repeating the whole index (SCRUM-910).
        first = errors[0] if errors and isinstance(errors[0], RecordingMiss) else None
        if first is not None and all(isinstance(error, RecordingMiss) for error in errors):
            raise ConditionsError(
                f"the offline recording covers {first.days} only, and has no wind for "
                f"{latitude:g}, {longitude:g} over {start:%Y-%m-%d %H:%M}–{end:%Y-%m-%d %H:%M} UTC"
            )
        raise ConditionsError("no wind source answered: " + "; ".join(refused))

    def _wind_split(
        self,
        latitude: float,
        longitude: float,
        start: datetime,
        end: datetime,
        now: datetime,
        warnings: list[str],
        choice: Model | None,
    ) -> Wind:
        """The archive up to this moment and the forecast from it, joined into one series.

        Each half keeps the model chain and the fallback warning it earned on its own; the join
        names both sources when they differ, so a reader can see the series changing at the moment.
        """
        before = self._wind(latitude, longitude, start, now, "archived", now, warnings, choice)
        after = self._wind(latitude, longitude, now, end, "forecast", now, warnings, choice)
        source = before.provenance.source
        if source != after.provenance.source:
            source = f"{source} then {after.provenance.source}"
        return Wind(
            provenance=replace(
                after.provenance,
                source=source,
                detail=(
                    f"{after.provenance.detail}; its hours before {now:%H:%M} UTC are the "
                    "archive's reconstruction"
                ),
            ),
            samples=_joined(before.samples, after.samples),
        )

    def _chosen(
        self,
        model: Model,
        latitude: float,
        longitude: float,
        start: datetime,
        end: datetime,
        mode: Mode,
        now: datetime,
        warnings: list[str],
    ) -> Wind:
        """One model, asked by name: a refusal says which model could not answer, and why."""
        if mode == "forecast" and model.horizon_hours is not None:
            limit = now + timedelta(hours=model.horizon_hours)
            if end > limit:
                raise ConditionsError(
                    f"{model.label} forecasts {model.horizon_hours:g} h ahead, and this window "
                    f"ends {end:%Y-%m-%d %H:%M} UTC; choose a model that reaches it or shorten "
                    "the window"
                )
        try:
            payload = self.source.wind(
                model.id, latitude, longitude, start.date(), end.date(), mode
            )
            samples = parse_wind(payload)
        except ConditionsError as error:
            raise ConditionsError(
                f"{model.label} was chosen and cannot serve this plan: {error}"
            ) from error
        return Wind(
            provenance=_provenance(model, mode, now, warnings, chosen=True), samples=samples
        )

    def place_current(
        self,
        points: Sequence[tuple[float, float]],
        start: datetime,
        end: datetime,
        *,
        draft_m: float | None = None,
        warnings: list[str] | None = None,
    ) -> PlaceCurrent:
        """The stations a course can reach, each read at the bin nearest the boat's draft.

        SCRUM-958. A station is fetched once per plan, not once per point, so a course is answered
        from the same handful of series however many marks and steps it has. A station that does
        not answer is named in the warnings and the others still answer.
        """
        notes = warnings if warnings is not None else []
        table = currents.load()
        reach: dict[str, float] = {}
        for latitude, longitude in points:
            for station in table.stations:
                distance = _nearest(station, latitude, longitude)
                if distance <= STATION_RADIUS_NM:
                    reach[station.id] = min(reach.get(station.id, distance), distance)
        if not reach:
            where = ", ".join(f"{latitude:g}, {longitude:g}" for latitude, longitude in points)
            raise ConditionsError(
                f"no current-prediction station within {STATION_RADIUS_NM:g} nm of {where}"
            )
        places: list[tuple[Station, tuple[CurrentSample, ...]]] = []
        for station_id, _ in sorted(reach.items(), key=lambda pair: pair[1])[:MAX_STATIONS]:
            station = table.station(station_id)
            asked = Station(
                station.id,
                station.name,
                station.latitude,
                station.longitude,
                station.bin_for(draft_m).number,
            )
            try:
                payload = self.source.current(asked, start.date(), end.date())
                places.append((asked, parse_currents(payload, asked)))
            except ConditionsError as error:
                notes.append(f"current station {station.name} was skipped: {error}")
        if not places:
            raise ConditionsError("no current station answered for this window")
        return PlaceCurrent(places=tuple(places), radius_nm=STATION_RADIUS_NM)

    def _current(
        self,
        latitude: float,
        longitude: float,
        start: datetime,
        end: datetime,
        now: datetime,
        warnings: list[str],
        *,
        points: Sequence[tuple[float, float]],
        draft_m: float | None = None,
    ) -> Current:
        """The stations near the course, blended at the point being read (SCRUM-958).

        The series is one point's hourly current, as before; what changed is that it comes from a
        field sampled here rather than a course-wide average, so a plan reads each pass from the
        station that covers it.
        """
        places = self.place_current(points, start, end, draft_m=draft_m, warnings=warnings)
        blended: list[CurrentSample] = []
        for at in _hours(start, end):
            sample = places.at(latitude, longitude, at)
            if sample is None:
                raise ConditionsError(
                    f"no current-prediction station within {STATION_RADIUS_NM:g} nm of "
                    f"{latitude}, {longitude}"
                )
            blended.append(sample)
        near = places.near(latitude, longitude)
        if len(near) == 1:
            warnings.append(
                f"current comes from one station ({near[0][1].name}) because no second "
                f"prediction station is within {STATION_RADIUS_NM:g} nm"
            )
        detail = (
            "harmonic current predictions from NOAA CO-OPS, not measurements; each station's set "
            "is its published mean flood or ebb direction, and the stations within "
            f"{STATION_RADIUS_NM:g} nm of a point are blended as vectors"
        )
        names = ", ".join(station.name for station, _ in places.places)
        return Current(
            provenance=Provenance(
                source=names,
                mode="prediction",
                detail=detail,
                resolution_km=None,
                retrieved_at=now,
            ),
            samples=tuple(blended),
            stations=tuple(station.name for station, _ in places.places),
            places=places,
        )

    def _waves(
        self,
        latitude: float,
        longitude: float,
        start: datetime,
        end: datetime,
        mode: Mode,
        now: datetime,
        warnings: list[str],
    ) -> Waves | None:
        """Waves for the point, or a warning saying why they are not shown. Never planned with."""
        try:
            payload = self.source.waves(latitude, longitude, start.date(), end.date())
            series = _wave_series(payload)
        except ConditionsError as error:
            warnings.append(f"waves are not shown: {error}")
            return None
        # The land cell is a reading of the series, not a parse failure: the hours are kept and
        # the warning says what a flat zero series means (SCRUM-696).
        land = wave_series_warning(series)
        if land is not None:
            warnings.append(f"waves: {land}")
        warnings.append(
            "waves are shown for reference only: the plan does not use them, and this grid is "
            "too coarse to resolve a pass"
        )
        return Waves(
            provenance=Provenance(
                source=WAVE_MODEL.label,
                mode=mode,
                detail="a model wave field on a 0.25° grid, not a measurement at this spot",
                resolution_km=WAVE_MODEL.resolution_km,
                retrieved_at=now,
            ),
            samples=_planner_waves(series),
        )

    def _tide(
        self,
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
        payload = self.source.tide(station, start.date(), end.date())
        return Tide(
            station=station,
            datum=MLLW_DATUM,
            samples=parse_tide(payload),
            provenance=Provenance(
                source=f"NOAA CO-OPS tide predictions, {station.name}",
                mode="prediction",
                detail=(
                    "harmonic tide predictions above mean lower low water, not a measured level"
                ),
                resolution_km=None,
                retrieved_at=now,
            ),
        )
