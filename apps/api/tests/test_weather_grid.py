"""The weather grid: geometry, batch fetch, cache, quota and the route (SCRUM-1488).

Every test runs against a fake source or transport; nothing touches the network. The recorded
fixtures cover one place, so the offline path is tested for the refusal it answers with.
"""

from __future__ import annotations

import json
import time
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient
from weather_core.providers.open_meteo import QuotaExceededError

from app import weather_grid
from app.config import Settings
from app.main import create_app
from app.weather import (
    GFS,
    HRRR,
    WAVE_MODEL,
    CachedSource,
    ConditionsError,
    ConditionsService,
    LiveSource,
    Mode,
    ModeChoice,
    RecordedSource,
    Source,
    Station,
    WeatherGridService,
    course_box,
    lattice,
)
from app.weather_cache import TTL_SECONDS, WeatherCache
from app.weather_usage import UpstreamUsage

FIXTURES = Path(__file__).resolve().parents[3] / "fixtures" / "weather"
RECORDING = FIXTURES / "readings" / "2026-11-07-san-juan"


def _payload(name: str) -> object:
    return json.loads((RECORDING / name).read_text())


CURRENTS = _payload("currents-PUG1703.json")

BOX = (-123.1, 48.45, -122.9, 48.6)
HOUR = datetime(2026, 11, 7, 18, tzinfo=UTC)
AFTER = datetime(2026, 12, 5, 21, 30, tzinfo=UTC)


def wind_payload(hour: datetime = HOUR, knots: float = 8.0, from_deg: float = 270.0) -> object:
    return {
        "hourly": {
            "time": [hour.strftime("%Y-%m-%dT%H:%M")],
            "wind_speed_10m": [knots],
            "wind_direction_10m": [from_deg],
        }
    }


def wave_payload(hour: datetime = HOUR, height_m: float = 0.6) -> object:
    return {
        "hourly": {
            "time": [hour.strftime("%Y-%m-%dT%H:%M")],
            "wave_height": [height_m],
            "wave_period": [8.0],
            "wave_direction": [200.0],
        }
    }


class GridSource:
    """A source answering every layer with a small payload, or a chosen failure."""

    def __init__(
        self,
        *,
        wind: object | None = None,
        waves: object | None = None,
        wind_errors: tuple[str, ...] = (),
        waves_error: bool = False,
        bad_wind_point: tuple[float, float] | None = None,
        bad_wave_point: tuple[float, float] | None = None,
        quota: bool = False,
    ) -> None:
        self.wind_answer: object = wind_payload() if wind is None else wind
        self.wave_answer: object = wave_payload() if waves is None else waves
        self.wind_errors = set(wind_errors)
        self.waves_error = waves_error
        self.bad_wind_point = bad_wind_point
        self.bad_wave_point = bad_wave_point
        self.quota = quota
        self.wind_calls: list[tuple[str, tuple[tuple[float, float], ...], Mode]] = []
        self.wave_calls: list[tuple[tuple[float, float], ...]] = []
        self.current_calls: list[str] = []

    def wind(
        self, model: str, latitude: float, longitude: float, start: date, end: date, mode: Mode
    ) -> object:
        if self.quota:
            raise QuotaExceededError("hip", reset_at=datetime(2026, 12, 10, 6, tzinfo=UTC))
        if model in self.wind_errors:
            raise ConditionsError(f"{model} has no output for that date")
        return self.wind_answer

    def current(self, station: Station, start: date, end: date) -> object:
        self.current_calls.append(station.id)
        return CURRENTS

    def tide(self, station: Station, start: date, end: date) -> object:
        return _payload("tide-9449880.json")

    def waves(self, latitude: float, longitude: float, start: date, end: date) -> object:
        if self.waves_error:
            raise ConditionsError("the marine model is not answering")
        return self.wave_answer

    def wind_batch(
        self,
        model: str,
        points: Sequence[tuple[float, float]],
        start: date,
        end: date,
        mode: Mode,
    ) -> list[object | None]:
        self.wind_calls.append((model, tuple(points), mode))
        if self.quota:
            raise QuotaExceededError("hip", reset_at=datetime(2026, 12, 10, 6, tzinfo=UTC))
        if model in self.wind_errors:
            raise ConditionsError(f"{model} has no output for that date")
        if self.bad_wind_point is not None and self.bad_wind_point in points:
            raise ConditionsError("no data is available for this location")
        return [self.wind_answer for _ in points]

    def waves_batch(
        self, points: Sequence[tuple[float, float]], start: date, end: date
    ) -> list[object | None]:
        self.wave_calls.append(tuple(points))
        if self.waves_error:
            raise ConditionsError("the marine model is not answering")
        if self.bad_wave_point is not None and self.bad_wave_point in points:
            raise ConditionsError("no data is available for this location")
        return [self.wave_answer for _ in points]


def _grid(
    source: GridSource,
    hour: datetime = HOUR,
    *,
    mode: ModeChoice = "auto",
    model: str | None = None,
    box: str = "chart",
) -> weather_grid.WeatherGrid:
    service = WeatherGridService(ConditionsService(source, clock=lambda: AFTER))
    return service.grid(*BOX, hour, mode, model=model, box=box)


def _axis_values(points: Sequence[tuple[float, float]]) -> tuple[float, ...]:
    return tuple(sorted({latitude for latitude, _ in points}))


def test_the_lattice_is_anchored_at_zero_and_covers_the_box() -> None:
    points = lattice(-123.1, 48.45, -122.9, 48.6, cols=18, rows=10)
    lats = _axis_values(points)
    lons = tuple(sorted({longitude for _, longitude in points}))
    assert 9 <= len(lats) <= 10
    assert 17 <= len(lons) <= 19
    # Anchored at 0, the points lie inside the box and span it to within one step.
    assert 48.45 - 1e-6 <= lats[0] <= lats[-1] <= 48.6 + 1e-6
    assert -123.1 - 1e-6 <= lons[0] <= lons[-1] <= -122.9 + 1e-6
    step = (lats[-1] - lats[0]) / (len(lats) - 1)
    assert all(round((lats[index + 1] - lats[index]) / step) == 1 for index in range(len(lats) - 1))
    assert lats[-1] - lats[0] >= (48.6 - 48.45) - step - 1e-6
    # Row-major: the first point is the north-west corner, the last the south-east one.
    assert points[0] == (lats[-1], lons[0])
    assert points[-1] == (lats[0], lons[-1])
    # A pan by one column asks the same coordinates again: the strip is shared in the cache.
    shifted = lattice(-123.0, 48.45, -122.8, 48.6, cols=18, rows=10)
    assert set(point for point in points if point[1] >= -123.0) <= set(shifted)


def test_a_grid_needs_two_columns_and_two_rows() -> None:
    with pytest.raises(ConditionsError, match="at least 2 columns and 2 rows"):
        lattice(-123.1, 48.45, -122.9, 48.6, cols=1, rows=10)


def test_a_box_too_narrow_for_two_lattice_points_is_refused() -> None:
    # Two columns put the step at the span, and this box lies inside one lattice step.
    with pytest.raises(ConditionsError, match="outside 2 to 20"):
        lattice(0.3, 48.4, 0.7, 48.6, cols=2, rows=10)


def test_a_course_box_adds_the_two_nm_margin_on_every_side() -> None:
    west, south, east, north = course_box(*BOX)
    assert west < BOX[0] and south < BOX[1] and east > BOX[2] and north > BOX[3]
    assert BOX[1] - south == pytest.approx(2.0 / 60.0, rel=1e-3)
    assert BOX[0] - west == pytest.approx(2.0 / (60.0 * 0.66), rel=2e-2)
    assert north - BOX[3] == pytest.approx(2.0 / 60.0, rel=1e-3)


def test_a_box_off_the_chart_or_with_no_area_is_refused() -> None:
    with pytest.raises(ConditionsError, match="west .* must lie west of east"):
        course_box(-122.9, 48.45, -123.1, 48.6)
    with pytest.raises(ConditionsError, match="south .* must lie south of north"):
        course_box(-123.1, 48.6, -122.9, 48.45)
    with pytest.raises(ConditionsError, match="not on the chart"):
        course_box(-200.0, 48.45, -122.9, 48.6)
    with pytest.raises(ConditionsError, match="not on the chart"):
        course_box(179.9, 48.45, 180.0, 48.6)


def test_the_grid_answers_row_major_with_each_layer_on_its_own_lattice() -> None:
    source = GridSource()
    result = _grid(source)
    assert result.hour == HOUR
    assert result.model == HRRR.id
    assert result.mode == "archived"
    assert result.cols == len({spot.longitude for spot in result.wind})
    assert result.rows == len({spot.latitude for spot in result.wind})
    assert len(result.wind) == result.cols * result.rows
    assert len(result.current) == len(result.wind)
    assert len(result.waves) == result.wave_cols * result.wave_rows
    assert result.wave_cols == 9 and result.wave_rows == 5
    assert result.wind[0].sample is not None and result.wind[0].sample.knots == 8.0
    assert result.wind[0].sample.from_deg == 270.0
    assert result.wind[0].latitude > result.wind[-1].latitude
    assert result.wind_provenance is not None
    assert result.wind_provenance.source == HRRR.label
    assert result.wind_provenance.resolution_km == HRRR.resolution_km
    assert result.wave_provenance is not None
    assert result.wave_provenance.source == WAVE_MODEL.label
    assert result.current_provenance is not None
    assert result.current_stations
    assert len(source.wind_calls) == 1
    assert source.wind_calls[0][0] == HRRR.id
    assert source.wind_calls[0][2] == "archived"
    assert len(source.wave_calls) == 1
    current = result.current[0].sample
    assert current is not None
    assert result.warnings == (
        f"{HRRR.label} does not publish its model run or issue time through this interface; "
        "the retrieval time is recorded instead",
    )


def test_the_grid_reads_the_forecast_after_this_moment() -> None:
    hour = datetime(2026, 12, 6, 12, tzinfo=UTC)
    source = GridSource(wind=wind_payload(hour), waves=wave_payload(hour))
    service = WeatherGridService(ConditionsService(source, clock=lambda: AFTER))
    result = service.grid(*BOX, hour, mode="auto")
    assert result.mode == "forecast"
    assert result.wind_provenance is not None
    assert result.wind_provenance.mode == "forecast"


def test_an_hour_around_this_moment_reads_the_forecast_and_says_so() -> None:
    source = GridSource(
        wind=wind_payload(datetime(2026, 12, 5, 21, tzinfo=UTC)),
        waves=wave_payload(datetime(2026, 12, 5, 21, tzinfo=UTC)),
    )
    hour = datetime(2026, 12, 5, 21, tzinfo=UTC)
    service = WeatherGridService(ConditionsService(source, clock=lambda: AFTER))
    result = service.grid(*BOX, hour, mode="auto")
    assert result.mode == "forecast"
    assert any("the hour spans this moment" in warning for warning in result.warnings)


def test_a_naive_or_part_hour_is_refused() -> None:
    service = WeatherGridService(ConditionsService(GridSource(), clock=lambda: AFTER))
    with pytest.raises(ConditionsError, match="must carry a timezone"):
        service.grid(*BOX, datetime(2026, 11, 7, 18))
    with pytest.raises(ConditionsError, match="not a whole hour"):
        service.grid(*BOX, HOUR.replace(minute=30))


def test_a_box_kind_other_than_chart_or_course_is_refused() -> None:
    with pytest.raises(ConditionsError, match="not a grid box kind"):
        _grid(GridSource(), box="viewport")


def test_a_course_grid_covers_the_box_with_its_margin() -> None:
    result = _grid(GridSource(), box="course")
    assert result.wind[0].latitude > BOX[3] + 0.029
    assert result.wind[0].longitude < BOX[0]


def test_an_unknown_model_is_refused_with_the_known_ones_named() -> None:
    with pytest.raises(ConditionsError, match="is not a model this planner asks"):
        _grid(GridSource(), model="gfs")


def test_wind_falls_back_to_gfs_when_hrrr_does_not_answer() -> None:
    source = GridSource(wind_errors=(HRRR.id,))
    result = _grid(source)
    assert result.model == GFS.id
    assert result.wind_provenance is not None
    assert result.wind_provenance.source == GFS.label
    assert result.wind[0].sample is not None
    assert any(
        f"wind fell back to {GFS.label} because {HRRR.label}" in warning
        for warning in result.warnings
    )


def test_a_chosen_model_that_cannot_answer_is_named_and_left_empty() -> None:
    result = _grid(GridSource(wind_errors=(HRRR.id,)), model=HRRR.id)
    assert result.model == HRRR.id
    assert result.wind_provenance is None
    assert all(spot.sample is None for spot in result.wind)
    assert any(
        f"wind is not shown: {HRRR.label} cannot answer" in warning for warning in result.warnings
    )
    # The current and wave layers still answer: one missing layer does not empty the grid.
    assert result.current_provenance is not None
    assert result.wave_provenance is not None


def test_when_no_wind_source_answers_the_grid_says_so() -> None:
    source = GridSource(wind_errors=(HRRR.id, GFS.id))
    result = _grid(source)
    assert result.wind_provenance is None
    assert result.model == HRRR.id
    assert any(
        "wind is not shown: no wind source answered" in warning for warning in result.warnings
    )


def test_a_point_with_no_wind_reading_is_named_not_zeroed() -> None:
    points = lattice(*BOX, cols=18, rows=10)
    bad = points[3]
    source = GridSource(bad_wind_point=bad)
    result = _grid(source)
    missing = [(spot.latitude, spot.longitude) for spot in result.wind if spot.sample is None]
    assert bad in missing
    # The split stops at its depth limit, so only the failing chunk stays empty and is named.
    assert 1 <= len(missing) < len(result.wind) // 2
    assert any(
        f"{len(missing)} of {len(result.wind)} wind points have no reading" in warning
        for warning in result.warnings
    )
    assert sum(1 for spot in result.wind if spot.sample is not None) == len(result.wind) - len(
        missing
    )


def test_an_hour_the_wind_payload_does_not_hold_is_empty_not_clamped() -> None:
    other = datetime(2026, 11, 7, 21, tzinfo=UTC)
    result = _grid(GridSource(wind=wind_payload(other), waves=wave_payload(other)))
    assert all(spot.sample is None for spot in result.wind)
    assert all(spot.sample is None for spot in result.waves)
    assert result.wind_provenance is None
    assert result.wave_provenance is None
    assert any("no wind source answered" in warning for warning in result.warnings)
    assert any("waves are not shown" in warning for warning in result.warnings)


def test_a_wind_payload_that_cannot_be_read_is_empty_and_named() -> None:
    result = _grid(GridSource(wind={"hourly": {"time": []}}, waves={"hourly": {"time": []}}))
    assert result.wind_provenance is None
    assert result.wave_provenance is None
    assert all(spot.sample is None for spot in result.wind)
    assert all(spot.sample is None for spot in result.waves)


def test_waves_that_all_fail_leave_their_layer_empty_and_named() -> None:
    result = _grid(GridSource(waves_error=True))
    assert result.wave_provenance is None
    assert all(spot.sample is None for spot in result.waves)
    assert any("waves are not shown" in warning for warning in result.warnings)
    assert result.wind_provenance is not None


def test_a_point_with_no_wave_reading_is_named() -> None:
    points = lattice(*BOX, cols=9, rows=5)
    bad = points[2]
    result = _grid(GridSource(bad_wave_point=bad))
    missing = [(spot.latitude, spot.longitude) for spot in result.waves if spot.sample is None]
    assert bad in missing
    assert any(
        f"{len(missing)} of {len(result.waves)} wave points have no reading" in warning
        for warning in result.warnings
    )
    assert result.wave_provenance is not None


def test_a_box_with_no_current_station_runs_without_current_but_still_answers() -> None:
    service = WeatherGridService(ConditionsService(GridSource(), clock=lambda: AFTER))
    result = service.grid(0.0, 0.0, 0.5, 0.5, HOUR)
    assert result.current_provenance is None
    assert result.current_stations == ()
    assert all(spot.sample is None for spot in result.current)
    assert result.wind_provenance is not None
    assert any("Water current data is not available" in warning for warning in result.warnings)


def test_current_points_outside_every_station_are_named() -> None:
    service = WeatherGridService(ConditionsService(GridSource(), clock=lambda: AFTER))
    # A wide box: some points lie inside a station's 20 nm radius, others outside it.
    result = service.grid(-123.6, 48.0, -122.0, 49.0, HOUR)
    missing = sum(1 for spot in result.current if spot.sample is None)
    assert missing > 0
    assert missing < len(result.current)
    assert result.current_provenance is not None
    assert any(
        "current points lie outside every station's 20 nm radius" in w for w in result.warnings
    )


def test_a_failing_batch_splits_within_its_depth_limit_and_names_the_empty_chunk() -> None:
    points = lattice(*BOX, cols=18, rows=10)
    bad = points[0]
    service = WeatherGridService(ConditionsService(GridSource(), clock=lambda: AFTER))
    calls = 0

    def always_fails(chunk: tuple[tuple[float, float], ...]) -> list[object | None]:
        nonlocal calls
        calls += 1
        raise ConditionsError("the upstream refused this chunk")

    failures: list[str] = []
    payloads = service._spread(always_fails, points, failures)
    assert failures == ["the upstream refused this chunk"] * (2**weather_grid.MAX_SPLIT_DEPTH)
    assert payloads == [None] * len(points)
    assert calls == 2 ** (weather_grid.MAX_SPLIT_DEPTH + 1) - 1
    # The single bad point in a real grid leaves its chunk empty at the limit and is named.
    source = GridSource(bad_wind_point=bad)
    result = _grid(source, model=HRRR.id)
    assert any(
        "wind points have no reading" in warning and f"{bad[0]:g}, {bad[1]:g}" in warning
        for warning in result.warnings
    )


def test_a_quota_error_reaches_the_route_as_a_named_503() -> None:
    source = GridSource(quota=True)
    with _client(source) as client:
        reply = client.get("/v1/weather-grid", params=_params())
    assert reply.status_code == 503
    assert "Open-Meteo request limit reached" in reply.json()["detail"]
    assert "2026-12-10T06:00:00+00:00" in reply.json()["detail"]


def _params(**overrides: object) -> dict[str, object]:
    params: dict[str, object] = {
        "west": BOX[0],
        "south": BOX[1],
        "east": BOX[2],
        "north": BOX[3],
        "hour": "2026-11-07T18:00:00Z",
        "mode": "archived",
        "model": HRRR.id,
    }
    params.update(overrides)
    return params


@contextmanager
def _client(source: Source) -> Iterator[TestClient]:
    conditions = ConditionsService(source, clock=lambda: AFTER)
    application = create_app(
        Settings(environment="test"), url="sqlite:///:memory:", conditions=conditions
    )
    try:
        with TestClient(application) as client:
            yield client
    finally:
        application.state.session_factory.kw["bind"].dispose()


def test_the_route_returns_wind_current_and_waves_for_the_box() -> None:
    with _client(GridSource()) as client:
        reply = client.get("/v1/weather-grid", params=_params())
    assert reply.status_code == 200
    body = reply.json()
    assert body["hour"] == "2026-11-07T18:00:00Z"
    assert body["model"] == HRRR.id
    assert body["mode"] == "archived"
    wind = body["wind"]
    current = body["current"]
    waves = body["waves"]
    assert wind["provenance"]["source"] == HRRR.label
    assert wind["provenance"]["resolution_km"] == 3.0
    assert wind["provenance"]["age_hours"] == 0.0
    assert len(wind["points"]) == body["cols"] * body["rows"]
    first = wind["points"][0]
    assert first["latitude"] > 48.6 - 0.02 and first["longitude"] <= -123.0
    assert first["from_deg"] == 270.0 and first["knots"] == 8.0
    assert current["provenance"]["mode"] == "prediction"
    assert current["stations"] and len(current["points"]) == len(wind["points"])
    assert current["points"][0]["drift_knots"] is not None
    assert waves["provenance"]["source"] == WAVE_MODEL.label
    assert waves["cols"] == 9 and waves["rows"] == 5
    assert len(waves["points"]) == waves["cols"] * waves["rows"]
    assert waves["points"][0]["height_m"] == 0.6
    assert body["warnings"]


def test_the_route_refuses_a_bad_box_hour_or_model_with_a_sentence() -> None:
    with _client(GridSource()) as client:
        bad_box = client.get("/v1/weather-grid", params=_params(west=-122.9, east=-123.1))
        naive = client.get("/v1/weather-grid", params=_params(hour="2026-11-07T18:00:00"))
        part = client.get("/v1/weather-grid", params=_params(hour="2026-11-07T18:30:00Z"))
        unknown = client.get("/v1/weather-grid", params=_params(model="gfs"))
    assert bad_box.status_code == 422
    assert "must lie west of east" in bad_box.json()["detail"]
    assert naive.status_code == 422
    assert "must carry a timezone" in naive.json()["detail"]
    assert part.status_code == 422
    assert "not a whole hour" in part.json()["detail"]
    assert unknown.status_code == 422
    assert "is not a model this planner asks" in unknown.json()["detail"]


def test_the_route_offline_names_the_one_place_the_recording_holds() -> None:
    source = RecordedSource(FIXTURES)
    params = _params(mode="auto")
    del params["model"]
    with _client(source) as client:
        reply = client.get("/v1/weather-grid", params=params)
    assert reply.status_code == 200
    body = reply.json()
    assert body["wind"]["provenance"] is None
    assert body["waves"]["provenance"] is None
    assert all(point["knots"] is None for point in body["wind"]["points"])
    assert body["current"]["provenance"] is not None
    assert any("holds one weather place" in warning for warning in body["warnings"])
    assert any("holds one weather place" in warning for warning in body["warnings"][1:])


def test_the_offline_source_refuses_both_batch_layers_by_name() -> None:
    source = RecordedSource(FIXTURES)
    with pytest.raises(ConditionsError, match="holds one weather place"):
        source.wind_batch(
            HRRR.id, [(48.5, -123.0)], date(2026, 11, 7), date(2026, 11, 7), "archived"
        )
    with pytest.raises(ConditionsError, match="holds one weather place"):
        source.waves_batch([(48.5, -123.0)], date(2026, 11, 7), date(2026, 11, 7))


class _Transport:
    """A fake HTTP transport that charges one weighted call per location, like Open-Meteo."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, dict[str, object]]] = []
        self.usage: UpstreamUsage | None = None
        self.fail_length: int | None = None

    def __call__(
        self, url: str, params: dict[str, object], *, timeout: float | None = None
    ) -> object:
        self.calls.append((url, params))
        if "tidesandcurrents" in url:
            return CURRENTS
        latitudes = str(params["latitude"]).split(",")
        if self.fail_length is not None:
            return [wind_payload() for _ in range(self.fail_length)]
        if self.usage is not None:
            self.usage.record(
                httpx.Response(200, headers={"x-ratelimit-cost": str(len(latitudes))})
            )
        is_wave = "marine" in url
        payload = wave_payload() if is_wave else wind_payload()
        if len(latitudes) == 1:
            return payload
        return [payload for _ in latitudes]


def test_live_batches_chunk_at_150_locations_and_count_each_call() -> None:
    transport = _Transport()
    source = LiveSource(transport)
    points = [(48.4 + index * 0.001, -123.0) for index in range(151)]
    day = date(2026, 11, 7)
    payloads = source.wind_batch(HRRR.id, points, day, day, "archived")
    assert len(payloads) == 151
    assert len(transport.calls) == 2
    first_url, first_params = transport.calls[0]
    assert "historical-forecast-api" in first_url
    assert len(str(first_params["latitude"]).split(",")) == 150
    assert first_params["start_date"] == "2026-11-07"
    second_url, second_params = transport.calls[1]
    assert len(str(second_params["latitude"]).split(",")) == 1
    assert "hourly" in second_params


def test_live_waves_batch_asks_the_marine_api_for_the_wave_model() -> None:
    transport = _Transport()
    source = LiveSource(transport)
    day = date(2026, 11, 7)
    payloads = source.waves_batch([(48.5, -123.0), (48.6, -123.1)], day, day)
    assert len(payloads) == 2
    url, params = transport.calls[0]
    assert "marine-api" in url
    assert params["models"] == WAVE_MODEL.id
    assert params["hourly"] == "wave_height,wave_period,wave_direction"


def test_live_batch_refuses_an_answer_whose_length_does_not_match() -> None:
    transport = _Transport()
    transport.fail_length = 2
    source = LiveSource(transport)
    day = date(2026, 11, 7)
    with pytest.raises(ConditionsError, match="answered 2 location"):
        source.wind_batch(HRRR.id, [(48.5, -123.0)], day, day, "forecast")


def test_live_batch_accepts_a_single_location_answer_as_an_object() -> None:
    transport = _Transport()
    source = LiveSource(transport)
    day = date(2026, 11, 7)
    payloads = source.wind_batch(GFS.id, [(48.5, -123.0)], day, day, "forecast")
    assert len(payloads) == 1
    assert "api.open-meteo.com" in transport.calls[0][0]


def test_a_second_grid_call_inside_30_minutes_costs_no_quota(tmp_path: Path) -> None:
    transport = _Transport()
    usage = UpstreamUsage(tmp_path / "cache.db")
    transport.usage = usage
    cache_clock = [time.time()]
    cached = CachedSource(
        LiveSource(transport),
        WeatherCache(tmp_path / "cache.db"),
        clock=lambda: cache_clock[0],
    )
    conditions = ConditionsService(cached, clock=lambda: AFTER)
    service = WeatherGridService(conditions)
    first = service.grid(*BOX, HOUR, mode="archived")
    after_first = usage.today()
    wind_calls = len(transport.calls)
    # One weighted call per wind location, one per wave location, none for the CO-OPS stations.
    assert after_first == len(first.wind) + len(first.waves)
    assert len(first.wind) > 150  # the wind grid takes two chunked requests
    second = service.grid(*BOX, HOUR, mode="archived")
    assert usage.today() == after_first
    assert len(transport.calls) == wind_calls
    assert [spot.sample for spot in second.wind] == [spot.sample for spot in first.wind]
    # Outside the 30-minute lifetime the points are fetched again and cost their locations.
    later = AFTER + timedelta(minutes=31)
    cache_clock[0] += TTL_SECONDS + 60
    later_service = WeatherGridService(ConditionsService(cached, clock=lambda: later))
    third = later_service.grid(*BOX, HOUR, mode="archived")
    assert len(third.wind) == len(first.wind)
    assert usage.today() == after_first + len(first.wind) + len(first.waves)


class _Counting(GridSource):
    """A grid source that counts the batch calls it was asked for."""

    def __init__(self) -> None:
        super().__init__()
        self.batch_calls = 0

    def wind_batch(
        self, model: str, points: Sequence[tuple[float, float]], start: date, end: date, mode: Mode
    ) -> list[object | None]:
        self.batch_calls += 1
        return [self.wind_answer for _ in points]

    def waves_batch(
        self, points: Sequence[tuple[float, float]], start: date, end: date
    ) -> list[object | None]:
        self.batch_calls += 1
        return [self.wave_answer for _ in points]


def test_cached_batches_fetch_only_the_missing_points_and_never_cache_an_empty_one(
    tmp_path: Path,
) -> None:
    source = _Counting()
    clock = [1000.0]
    cached = CachedSource(source, WeatherCache(tmp_path / "cache.db"), clock=lambda: clock[0])
    day = date(2026, 11, 7)
    points = [(48.5, -123.0), (48.6, -123.1)]
    first = cached.wind_batch(HRRR.id, points, day, day, "archived")
    assert isinstance(first[0], dict) and isinstance(first[1], dict)
    assert source.batch_calls == 1
    again = cached.wind_batch(HRRR.id, points, day, day, "archived")
    assert again == first
    assert source.batch_calls == 1
    # One new point asks for that point only.
    third = cached.wind_batch(HRRR.id, [*points, (48.7, -123.2)], day, day, "archived")
    assert len(third) == 3
    assert source.batch_calls == 2
    # Waves live on their own kind and are cached the same way.
    waves = cached.waves_batch(points, day, day)
    assert len(waves) == 2 and source.batch_calls == 3
    assert cached.waves_batch(points, day, day) == waves
    assert source.batch_calls == 3


def test_a_cached_batch_leaves_a_none_payload_out_of_the_cache(tmp_path: Path) -> None:
    class _Empty(_Counting):
        def wind_batch(
            self,
            model: str,
            points: Sequence[tuple[float, float]],
            start: date,
            end: date,
            mode: Mode,
        ) -> list[object | None]:
            self.batch_calls += 1
            return [None for _ in points]

    source = _Empty()
    cached = CachedSource(source, WeatherCache(tmp_path / "cache.db"), clock=lambda: 1000.0)
    day = date(2026, 11, 7)
    points = [(48.5, -123.0)]
    assert cached.wind_batch(HRRR.id, points, day, day, "archived") == [None]
    assert cached.wind_batch(HRRR.id, points, day, day, "archived") == [None]
    assert source.batch_calls == 2


def test_the_grid_constants_match_the_spikes() -> None:
    assert weather_grid.CHART_WIDTH_PX == 1440 and weather_grid.CHART_HEIGHT_PX == 820
    assert weather_grid.WIND_SPACING_PX == 80 and weather_grid.WAVE_SPACING_PX == 160
    assert weather_grid.MAX_GRID_DIM == 20
    assert weather_grid.COURSE_MARGIN_NM == 2.0
    assert weather_grid.GRID_MAX_STATIONS == 8
