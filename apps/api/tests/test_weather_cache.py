"""The planner's payload cache: exact keys, one upstream call, and an expiry that is honoured."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from pathlib import Path

from app.weather import (
    CURRENT_STATIONS,
    HRRR,
    WAVE_MODEL,
    CachedSource,
    Mode,
    Station,
)
from app.weather_cache import TTL_SECONDS, WeatherCache, default_cache_path


class CountingSource:
    """A source that counts the questions it was asked and answers with a fixed payload."""

    def __init__(self, payload: object | None = None) -> None:
        self.payload: object = {"hourly": {"time": []}} if payload is None else payload
        self.calls: list[tuple[object, ...]] = []

    def wind(
        self, model: str, latitude: float, longitude: float, start: date, end: date, mode: str
    ) -> object:
        self.calls.append(("wind", model, latitude, longitude, start, end, mode))
        return self.payload

    def current(self, station: Station, start: date, end: date) -> object:
        self.calls.append(("current", station.id, start, end))
        return self.payload

    def tide(self, station: Station, start: date, end: date) -> object:
        self.calls.append(("tide", station.id, start, end))
        return self.payload

    def waves(self, latitude: float, longitude: float, start: date, end: date) -> object:
        self.calls.append(("waves", latitude, longitude, start, end))
        return self.payload

    def wind_batch(
        self,
        model: str,
        points: Sequence[tuple[float, float]],
        start: date,
        end: date,
        mode: Mode,
    ) -> list[object | None]:
        self.calls.append(("wind_batch", model, tuple(points), start, end, mode))
        return [self.payload for _ in points]

    def waves_batch(
        self, points: Sequence[tuple[float, float]], start: date, end: date
    ) -> list[object | None]:
        self.calls.append(("waves_batch", tuple(points), start, end))
        return [self.payload for _ in points]


def test_the_cache_file_sits_beside_a_file_database_and_nowhere_for_memory() -> None:
    assert default_cache_path("sqlite:////data/app.db") is not None
    assert str(default_cache_path("sqlite:////data/app.db")) == "/data/weather_cache.db"
    assert default_cache_path("sqlite:///:memory:") is None
    assert default_cache_path("postgresql://db/app") is None


def test_one_question_is_one_call_and_a_neighbour_is_another(tmp_path: Path) -> None:
    source = CountingSource()
    cache = WeatherCache(tmp_path / "cache.db")
    clock = [1000.0]
    cached = CachedSource(source, cache, clock=lambda: clock[0])
    start, end = date(2026, 11, 7), date(2026, 11, 8)

    first = cached.wind(HRRR.id, 48.53, -122.95, start, end, "archived")
    second = cached.wind(HRRR.id, 48.53, -122.95, start, end, "archived")
    neighbour = cached.wind(HRRR.id, 48.531, -122.95, start, end, "archived")

    assert first == second == neighbour == source.payload
    assert len(source.calls) == 2

    clock[0] += TTL_SECONDS + 1
    cached.wind(HRRR.id, 48.53, -122.95, start, end, "archived")
    assert len(source.calls) == 3


def test_every_source_question_goes_through_the_cache(tmp_path: Path) -> None:
    source = CountingSource()
    cache = WeatherCache(tmp_path / "cache.db")
    cached = CachedSource(source, cache, clock=lambda: 1000.0)
    start, end = date(2026, 11, 7), date(2026, 11, 8)
    station = CURRENT_STATIONS[0]

    for _ in range(2):
        cached.current(station, start, end)
        cached.tide(station, start, end)
        cached.waves(48.53, -122.95, start, end)

    assert len(source.calls) == 3
    assert {call[0] for call in source.calls} == {"current", "tide", "waves"}
    assert cached.waves(48.53, -122.95, start, end) == source.payload


def test_a_payload_that_is_not_an_object_is_served_but_not_stored(tmp_path: Path) -> None:
    source = CountingSource(payload=[1, 2, 3])
    cache = WeatherCache(tmp_path / "cache.db")
    cached = CachedSource(source, cache, clock=lambda: 1000.0)
    start, end = date(2026, 11, 7), date(2026, 11, 8)

    assert cached.wind(HRRR.id, 48.53, -122.95, start, end, "archived") == [1, 2, 3]
    assert cached.wind(HRRR.id, 48.53, -122.95, start, end, "archived") == [1, 2, 3]
    assert len(source.calls) == 2


def test_the_wave_question_carries_the_model_it_asked(tmp_path: Path) -> None:
    source = CountingSource()
    cache = WeatherCache(tmp_path / "cache.db")
    cached = CachedSource(source, cache, clock=lambda: 1000.0)
    start, end = date(2026, 11, 7), date(2026, 11, 8)

    cached.waves(48.53, -122.95, start, end)
    row = cache.entry(
        kind="waves",
        detail=WAVE_MODEL.id,
        latitude=48.53,
        longitude=-122.95,
        start=start.isoformat(),
        end=end.isoformat(),
        mode="auto",
    ).get(1000.0)

    assert row is not None
    assert row.cached_at == 1000.0
