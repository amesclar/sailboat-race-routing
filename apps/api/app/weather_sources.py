"""The four sources an answer comes from: recorded, live, the package transport and the cache
(SCRUM-996)."""

from __future__ import annotations

import asyncio
import json
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Protocol

import httpx
from weather_core.client import WeatherClient
from weather_core.policy.models import ModelCatalogue, ModelMetadata
from weather_core.profile import Messages, Profile
from weather_core.providers.open_meteo import QuotaExceededError, forecast_params
from weather_core.transport.http import close_client

from app.weather_cache import WeatherCache
from app.weather_parse import _list, _number, _object, _text
from app.weather_records import (
    COOPS,
    COOPS_APPLICATION,
    FORECAST_HORIZON_DAYS,
    GFS,
    GRID_REQUEST_MAX_POINTS,
    OPEN_METEO_ARCHIVE,
    OPEN_METEO_FORECAST,
    OPEN_METEO_MARINE,
    RECORDED_RADIUS_DEG,
    WAVE_MODEL,
    WIND_MODELS,
    ConditionsError,
    Mode,
    RecordingMiss,
    Station,
)
from app.weather_usage import UpstreamUsage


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

    def wind_batch(
        self,
        model: str,
        points: Sequence[tuple[float, float]],
        start: date,
        end: date,
        mode: Mode,
    ) -> list[object | None]:
        """One whole-day wind payload per point, aligned with `points`, None where empty."""

    def waves_batch(
        self, points: Sequence[tuple[float, float]], start: date, end: date
    ) -> list[object | None]:
        """One whole-day wave payload per point, aligned with `points`, None where empty."""


# The offline recording holds one place, so a grid would be that one place repeated everywhere.
RECORDING_GRID_REFUSAL = (
    "the offline recording holds one weather place, so it cannot answer a weather grid; "
    "the grid needs the live weather service, or a recording that covers several places"
)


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

    def wind_batch(
        self,
        model: str,
        points: Sequence[tuple[float, float]],
        start: date,
        end: date,
        mode: Mode,
    ) -> list[object | None]:
        """Refused: a recording answers one place, and a grid would repeat it for every cell."""
        raise ConditionsError(RECORDING_GRID_REFUSAL)

    def waves_batch(
        self, points: Sequence[tuple[float, float]], start: date, end: date
    ) -> list[object | None]:
        """Refused for the same reason as `wind_batch`."""
        raise ConditionsError(RECORDING_GRID_REFUSAL)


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

    def _locations(
        self,
        base: str,
        params: dict[str, object],
        points: Sequence[tuple[float, float]],
        start: date,
        end: date,
    ) -> list[object | None]:
        """One multi-coordinate request per chunk of at most 150 points, one at a time.

        Open-Meteo charges one weighted call per location whatever the chunk holds, so chunking
        costs no quota; it only keeps the URL inside the service's length limit (SCRUM-1189).
        """
        payloads: list[object | None] = []
        for offset in range(0, len(points), GRID_REQUEST_MAX_POINTS):
            chunk = points[offset : offset + GRID_REQUEST_MAX_POINTS]
            reply = self.transport(
                base,
                {
                    **params,
                    "latitude": ",".join(f"{latitude:.6f}" for latitude, _ in chunk),
                    "longitude": ",".join(f"{longitude:.6f}" for _, longitude in chunk),
                    "start_date": start.isoformat(),
                    "end_date": end.isoformat(),
                    "timezone": "UTC",
                },
            )
            items = reply if isinstance(reply, list) else [reply]
            if len(items) != len(chunk):
                raise ConditionsError(
                    f"the weather service answered {len(items)} location(s) for a chunk of "
                    f"{len(chunk)}, so the grid cannot be matched to its points"
                )
            payloads.extend(items)
        return payloads

    def wind_batch(
        self,
        model: str,
        points: Sequence[tuple[float, float]],
        start: date,
        end: date,
        mode: Mode,
    ) -> list[object | None]:
        """Ask Open-Meteo for hourly wind at every point, one chunked request at a time."""
        base = OPEN_METEO_ARCHIVE if mode == "archived" else OPEN_METEO_FORECAST
        return self._locations(
            base,
            {
                **forecast_params(model),
                "hourly": "wind_speed_10m,wind_direction_10m",
            },
            points,
            start,
            end,
        )

    def waves_batch(
        self, points: Sequence[tuple[float, float]], start: date, end: date
    ) -> list[object | None]:
        """Ask the marine API for hourly waves at every point, one chunked request at a time."""
        return self._locations(
            OPEN_METEO_MARINE,
            {
                "hourly": "wave_height,wave_period,wave_direction",
                "models": WAVE_MODEL.id,
            },
            points,
            start,
            end,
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

    def _load_batch(
        self,
        kind: str,
        detail: str,
        points: Sequence[tuple[float, float]],
        start: date,
        end: date,
        mode: str,
        load: Callable[[Sequence[tuple[float, float]]], list[object | None]],
    ) -> list[object | None]:
        """One cache row per lattice point and UTC day; only the missing points are fetched.

        A payload that is not a reading (None, a failed chunk) is not cached, so a passing
        failure cannot keep a point empty for the next half hour.
        """
        entries = [
            self.cache.entry(
                kind=kind,
                detail=detail,
                latitude=latitude,
                longitude=longitude,
                start=start.isoformat(),
                end=end.isoformat(),
                mode=mode,
            )
            for latitude, longitude in points
        ]
        results: list[object | None] = [None] * len(points)
        misses: list[int] = []
        for index, entry in enumerate(entries):
            cached = entry.get(self.clock())
            if cached is not None:
                results[index] = cached.payload
            else:
                misses.append(index)
        if misses:
            fetched = load([points[index] for index in misses])
            for index, payload in zip(misses, fetched, strict=True):
                results[index] = payload
                if isinstance(payload, dict):
                    entries[index].put(payload, self.clock())
        return results

    def wind_batch(
        self,
        model: str,
        points: Sequence[tuple[float, float]],
        start: date,
        end: date,
        mode: Mode,
    ) -> list[object | None]:
        """Cached per lattice point, model and UTC day (SCRUM-1189)."""
        return self._load_batch(
            "wind-grid",
            model,
            points,
            start,
            end,
            mode,
            lambda chunk: self.source.wind_batch(model, chunk, start, end, mode),
        )

    def waves_batch(
        self, points: Sequence[tuple[float, float]], start: date, end: date
    ) -> list[object | None]:
        """Cached per lattice point and UTC day, on its own kind beside the wind."""
        return self._load_batch(
            "wave-grid",
            WAVE_MODEL.id,
            points,
            start,
            end,
            "auto",
            lambda chunk: self.source.waves_batch(chunk, start, end),
        )
