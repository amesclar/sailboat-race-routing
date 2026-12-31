"""Conditions from free sources: parsing, provenance, refusal, and the recorded reference weekend.

Every test here runs against a recorded payload or a fake transport. Nothing touches the network:
the fixtures are the responses the live services gave on 2026-12-05, committed with their URLs.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient
from weather_core.client import WeatherClient
from weather_core.models.marine import CurrentSample as CoreCurrentSample
from weather_core.providers.open_meteo import QuotaExceededError

from app import currents, weather, weather_parse, weather_service
from app.config import Settings
from app.main import create_app
from app.weather import (
    ARCHIVE_START,
    CURRENT_STATIONS,
    FORECAST_HORIZON_DAYS,
    GFS,
    HRRR,
    WIND_MODELS,
    CachedSource,
    ConditionsError,
    ConditionsService,
    CurrentSample,
    LiveSource,
    Provenance,
    RecordedSource,
    WaveSample,
    WindSample,
    _current_at,
    _wind_at,
    conditions_series,
    parse_currents,
    parse_tide,
    parse_waves,
    parse_wind,
)
from app.weather_cache import WeatherCache

FIXTURES = Path(__file__).resolve().parents[3] / "fixtures" / "weather"
RECORDING = FIXTURES / "readings" / "2026-11-07-san-juan"


def _payload(name: str) -> object:
    return json.loads((RECORDING / name).read_text())


WIND = _payload("wind-hrrr.json")
WAVES = _payload("waves-gfswave.json")
CURRENTS = _payload("currents-PUG1703.json")
TIDE = _payload("tide-9449880.json")

# The reference weekend, and a moment after it: everything about the weekend is archive work.
START = datetime(2026, 11, 7, 10, tzinfo=UTC)
END = datetime(2026, 11, 8, 18, tzinfo=UTC)
AFTER = datetime(2026, 12, 5, 21, 30, tzinfo=UTC)


def _service(now: datetime = AFTER) -> ConditionsService:
    return ConditionsService(RecordedSource(FIXTURES), clock=lambda: now)


class FakeSource:
    """A source whose answers are chosen per model and per station, failures included."""

    def __init__(
        self,
        *,
        wind: dict[str, object] | None = None,
        currents: dict[str, object] | None = None,
        tide: object = TIDE,
        waves: object = WAVES,
        wind_errors: tuple[str, ...] = (),
        current_errors: tuple[str, ...] = (),
    ) -> None:
        self.wind_payloads = {HRRR.id: WIND, GFS.id: WIND, **(wind or {})}
        self.current_payloads = {station.id: CURRENTS for station in CURRENT_STATIONS} | (
            currents or {}
        )
        self.tide_payload = tide
        self.waves_payload = waves
        self.wind_errors = set(wind_errors)
        self.current_errors = set(current_errors)

    def wind(
        self, model: str, latitude: float, longitude: float, start: date, end: date, mode: str
    ) -> object:
        if model in self.wind_errors:
            raise ConditionsError(f"{model} has no output for that date")
        return self.wind_payloads.get(model, WIND)

    def current(self, station: weather.Station, start: date, end: date) -> object:
        if station.id in self.current_errors:
            raise ConditionsError(f"{station.id} is not answering")
        return self.current_payloads.get(station.id, CURRENTS)

    def tide(self, station: weather.Station, start: date, end: date) -> object:
        return self.tide_payload

    def waves(self, latitude: float, longitude: float, start: date, end: date) -> object:
        return self.waves_payload

    def wind_batch(
        self,
        model: str,
        points: Sequence[tuple[float, float]],
        start: date,
        end: date,
        mode: weather.Mode,
    ) -> list[object | None]:
        return [
            self.wind(model, latitude, longitude, start, end, mode)
            for latitude, longitude in points
        ]

    def waves_batch(
        self,
        points: Sequence[tuple[float, float]],
        start: date,
        end: date,
    ) -> list[object | None]:
        return [self.waves(latitude, longitude, start, end) for latitude, longitude in points]


def test_the_recorded_weekend_parses_into_hourly_wind() -> None:
    samples = parse_wind(WIND)
    assert len(samples) == 48
    assert samples[0] == WindSample(at=datetime(2026, 11, 7, tzinfo=UTC), from_deg=192.0, knots=4.6)
    assert samples[-1].at == datetime(2026, 11, 8, 23, tzinfo=UTC)
    assert all(0 <= sample.from_deg < 360 for sample in samples)


def test_a_hour_the_model_left_empty_is_dropped_not_zeroed() -> None:
    payload = {
        "hourly": {
            "time": ["2026-11-07T00:00", "2026-11-07T01:00"],
            "wind_speed_10m": [8.0, None],
            "wind_direction_10m": [270, 100],
        }
    }
    assert [sample.knots for sample in parse_wind(payload)] == [8.0]


@pytest.mark.parametrize(
    ("payload", "message"),
    [
        ([], "is not an object"),
        ({}, "hourly is not an object"),
        ({"hourly": {"time": "2026-11-07T00:00"}}, "hourly.time is not a list"),
        (
            {"hourly": {"time": ["x"], "wind_speed_10m": [1], "wind_direction_10m": [1]}},
            "is not a timestamp",
        ),
        (
            {
                "hourly": {
                    "time": ["2026-11-07T00:00"],
                    "wind_speed_10m": ["brisk"],
                    "wind_direction_10m": [1],
                }
            },
            "not a number",
        ),
        (
            {
                "hourly": {
                    "time": ["2026-11-07T00:00"],
                    "wind_speed_10m": [True],
                    "wind_direction_10m": [1],
                }
            },
            "not a number",
        ),
        (
            {"hourly": {"time": [1], "wind_speed_10m": [8], "wind_direction_10m": [1]}},
            "not text",
        ),
        (
            {"hourly": {"time": [], "wind_speed_10m": [], "wind_direction_10m": []}},
            "no usable hours",
        ),
        (
            {
                "hourly": {
                    "time": ["2026-11-07T00:00"],
                    "wind_speed_10m": [float("nan")],
                    "wind_direction_10m": [1],
                }
            },
            "not finite",
        ),
    ],
)
def test_a_wind_response_that_is_not_one_is_refused_by_name(payload: object, message: str) -> None:
    with pytest.raises(ConditionsError, match=message):
        parse_wind(payload)


def test_the_current_prediction_is_read_as_flood_or_ebb_not_a_bare_number() -> None:
    station = CURRENT_STATIONS[0]
    samples = parse_currents(CURRENTS, station)
    assert len(samples) == 48
    # The first recorded hour is -2.74 kn: ebb, towards the station's mean ebb direction.
    assert samples[0] == CurrentSample(
        at=datetime(2026, 11, 7, tzinfo=UTC), set_deg=168.0, drift_knots=2.74
    )
    flood = [sample for sample in samples if sample.set_deg == 347.0]
    assert flood and all(sample.drift_knots > 0 for sample in flood)


def test_the_current_parser_is_an_adapter_over_the_shared_one(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """SCRUM-693: the payload walk is weather-core's; here it is mapped to planner samples only."""
    core = CoreCurrentSample(time=datetime(2026, 11, 7, tzinfo=UTC), set_deg=10.0, drift_knots=1.5)
    calls: list[tuple[object, str]] = []

    def shared(payload: object, station: str) -> tuple[CoreCurrentSample, ...]:
        calls.append((payload, station))
        return (core,)

    monkeypatch.setattr(weather_parse, "core_parse_currents", shared)
    payload: object = {"current_predictions": {"cp": []}}
    samples = weather.parse_currents(payload, CURRENT_STATIONS[0])
    assert calls == [(payload, CURRENT_STATIONS[0].id)]
    assert samples == (CurrentSample(at=core.time, set_deg=10.0, drift_knots=1.5),)


@pytest.mark.parametrize(
    ("payload", "message"),
    [
        ([], "is not an object"),
        ({}, "cp is not an object"),
        ({"current_predictions": {"cp": {}}}, "is not a list"),
        ({"current_predictions": {"cp": []}}, "no usable hours"),
        (
            {
                "current_predictions": {
                    "cp": [{"Velocity_Major": "x", "meanFloodDir": 1, "meanEbbDir": 2}]
                }
            },
            "not a number",
        ),
        (
            {
                "current_predictions": {
                    "cp": [{"Velocity_Major": 1, "meanFloodDir": 1, "meanEbbDir": 2, "Time": 5}]
                }
            },
            "not text",
        ),
        (
            {
                "current_predictions": {
                    "cp": [{"Velocity_Major": 1, "meanFloodDir": 1, "meanEbbDir": 2, "Time": "x"}]
                }
            },
            "not a timestamp",
        ),
    ],
)
def test_a_current_response_that_is_not_one_is_refused_by_name(
    payload: object, message: str
) -> None:
    with pytest.raises(ConditionsError, match=message):
        parse_currents(payload, CURRENT_STATIONS[0])


def test_tide_is_read_in_feet_and_stored_in_metres() -> None:
    samples = parse_tide(TIDE)
    assert samples[0].at == datetime(2026, 11, 7, tzinfo=UTC)
    assert samples[0].height_m == pytest.approx(2.057, abs=0.001)
    # The datum travels with every height; CO-OPS publishes above MLLW (SCRUM-696).
    assert samples[0].datum == "MLLW"
    assert len(samples) == 48


@pytest.mark.parametrize(
    ("payload", "message"),
    [
        ([], "is not an object"),
        ({}, "predictions is not a list"),
        ({"predictions": []}, "no usable hours"),
        ({"predictions": [{"v": "tall"}]}, "not a number"),
        ({"predictions": [{"v": 6.7}]}, "not text"),
        ({"predictions": [{"v": 6.7, "t": "later"}]}, "not a timestamp"),
        ({"predictions": [{"v": 6.7, "t": "2026-11-07 00:00"}, 5]}, "is not an object"),
    ],
)
def test_a_tide_response_that_is_not_one_is_refused_by_name(payload: object, message: str) -> None:
    with pytest.raises(ConditionsError, match=message):
        parse_tide(payload)


def test_a_second_identical_plan_costs_no_upstream_call(tmp_path: Path) -> None:
    """The ticket's acceptance test: one plan, then the same plan, is one set of calls."""

    class Counting(FakeSource):
        def __init__(self) -> None:
            super().__init__()
            self.calls = 0

        def wind(
            self, model: str, latitude: float, longitude: float, start: date, end: date, mode: str
        ) -> object:
            self.calls += 1
            return super().wind(model, latitude, longitude, start, end, mode)

        def current(self, station: weather.Station, start: date, end: date) -> object:
            self.calls += 1
            return super().current(station, start, end)

        def tide(self, station: weather.Station, start: date, end: date) -> object:
            self.calls += 1
            return super().tide(station, start, end)

        def waves(self, latitude: float, longitude: float, start: date, end: date) -> object:
            self.calls += 1
            return super().waves(latitude, longitude, start, end)

    source = Counting()
    cached = CachedSource(source, WeatherCache(tmp_path / "cache.db"), clock=lambda: 1000.0)
    service = ConditionsService(cached, clock=lambda: AFTER)

    service.report(48.53, -122.95, START, END)
    first = source.calls
    service.report(48.53, -122.95, START, END)

    assert first == 5  # HRRR, two current stations, Friday Harbor and the wave cell
    assert source.calls == first


def test_the_recording_answers_the_reference_weekend_with_provenance() -> None:
    report = _service().report(48.53, -122.95, START, END)
    assert report.wind.provenance.source == HRRR.label
    assert report.wind.provenance.mode == "archived"
    assert report.wind.provenance.resolution_km == 3.0
    assert "reconstruction, not an observation" in report.wind.provenance.detail
    assert len(report.wind.samples) == 48
    assert report.current.provenance.mode == "prediction"
    assert len(report.current.stations) == 2
    assert "Wasp Passage narrows" in report.current.stations
    assert "San Juan Channel, south entrance" in report.current.stations
    assert len(report.current.samples) == 33
    assert report.tide is not None
    assert report.tide.station.id == "9449880"
    assert report.tide.datum == "MLLW"
    assert any("does not publish its model run" in warning for warning in report.warnings)
    assert report.waves is not None
    assert all(sample.height_m == 0 for sample in report.waves.samples)
    assert any(
        "land cell with no sea point" in warning and warning.startswith("waves")
        for warning in report.warnings
    )


def _wind_with_first_speed(knots: float) -> dict[str, object]:
    """The recorded wind with one hour changed, so a model's answer is visibly its own."""
    payload = json.loads(json.dumps(WIND))
    hourly = payload["hourly"]
    assert isinstance(hourly, dict)
    hourly["wind_speed_10m"][0] = knots
    return dict(payload)


def test_the_models_a_crew_may_choose_are_the_chain_the_planner_walks() -> None:
    """One tuple: a model cannot be pickable and unsupported, or supported and absent."""
    assert tuple(model.id for model in WIND_MODELS) == (HRRR.id, GFS.id)


def test_a_chosen_model_is_asked_alone_and_moves_the_numbers_it_serves() -> None:
    """The crew's model answers by itself, and its provenance says the choice was theirs."""
    source = FakeSource(wind={GFS.id: _wind_with_first_speed(9.9)})
    chosen = ConditionsService(source, clock=lambda: AFTER).report(
        48.53, -122.95, START, END, model=GFS.id
    )
    automatic = ConditionsService(source, clock=lambda: AFTER).report(48.53, -122.95, START, END)

    assert chosen.wind.provenance.source == GFS.label
    assert chosen.wind.provenance.resolution_km == 13.0
    assert "the crew chose this model" in chosen.wind.provenance.detail
    assert chosen.wind.samples[0].knots == 9.9
    assert automatic.wind.provenance.source == HRRR.label
    assert automatic.wind.samples[0].knots == 4.6
    assert "the crew chose" not in automatic.wind.provenance.detail


def test_a_chosen_model_that_cannot_answer_is_refused_in_its_own_name() -> None:
    """No silent fallback from a model somebody picked: the refusal is the model's (SCRUM-842)."""
    source = FakeSource(wind_errors=(GFS.id,))
    with pytest.raises(ConditionsError, match="NOAA GFS .* was chosen and cannot serve this plan"):
        ConditionsService(source, clock=lambda: AFTER).report(
            48.53, -122.95, START, END, model=GFS.id
        )
    # The same failure inside the chain is a step to the next model, because nothing was chosen.
    automatic = ConditionsService(source, clock=lambda: AFTER).report(48.53, -122.95, START, END)
    assert automatic.wind.provenance.source == HRRR.label


def test_a_chosen_model_that_does_not_reach_the_window_is_refused_with_its_horizon() -> None:
    """HRRR stops at 48 h; a longer forecast is GFS's, and the refusal says whose limit it is."""
    start = datetime(2026, 12, 7, 10, tzinfo=UTC)
    end = datetime(2026, 12, 12, 10, tzinfo=UTC)
    with pytest.raises(ConditionsError, match="NOAA HRRR .* forecasts 48 h ahead"):
        _service().report(48.53, -122.95, start, end, model=HRRR.id)
    # A window inside its horizon is answered, so the limit is the model's and not a blanket ban.
    short_start = datetime(2026, 12, 6, 10, tzinfo=UTC)
    short = ConditionsService(FakeSource(), clock=lambda: AFTER).report(
        48.53, -122.95, short_start, short_start + timedelta(hours=12), model=HRRR.id
    )
    assert short.wind.provenance.source == HRRR.label


def test_an_unknown_model_is_refused_naming_the_ones_that_exist() -> None:
    with pytest.raises(ConditionsError, match="ncep_nam_conus") as refused:
        _service().report(48.53, -122.95, START, END, model="ncep_nam_conus")
    assert HRRR.id in str(refused.value)
    assert GFS.id in str(refused.value)


class ArchiveWithoutHrrr(FakeSource):
    """HRRR keeps no archive, so the half before the moment is GFS's and the half after is not."""

    def wind(
        self, model: str, latitude: float, longitude: float, start: date, end: date, mode: str
    ) -> object:
        if model == HRRR.id and mode == "archived":
            raise ConditionsError(f"{model} has no output for that date")
        return super().wind(model, latitude, longitude, start, end, mode)


def test_a_split_window_names_both_models_when_its_halves_differ() -> None:
    clock = datetime(2026, 11, 7, 12, tzinfo=UTC)
    service = ConditionsService(ArchiveWithoutHrrr(), clock=lambda: clock)
    report = service.report(48.53, -122.95, START, END)
    assert " then " in report.wind.provenance.source
    assert any("fell back to" in warning for warning in report.warnings)


def test_a_window_that_spans_now_takes_the_archive_then_the_forecast() -> None:
    """A plan starts now: the hours before it are archived and the rest are forecast (SCRUM-924)."""
    clock = datetime(2026, 11, 7, 12, tzinfo=UTC)
    report = _service(now=clock).report(48.53, -122.95, START, END)
    assert any(sample.at < clock for sample in report.wind.samples)
    assert any(sample.at > clock for sample in report.wind.samples)
    assert any("spans this moment" in warning for warning in report.warnings)
    assert "archive" in report.wind.provenance.detail


def test_a_future_window_past_the_horizon_is_refused_with_the_horizon_named() -> None:
    now = datetime(2026, 12, 5, 21, 30, tzinfo=UTC)
    beyond = now + timedelta(days=FORECAST_HORIZON_DAYS + 1)
    with pytest.raises(ConditionsError, match=f"{FORECAST_HORIZON_DAYS}-day"):
        _service(now=now).report(48.53, -122.95, beyond, beyond + timedelta(hours=6))


def test_a_window_before_the_archive_is_refused() -> None:
    """HRRR and GFS answer from 2018-01-01, so the day before it is refused by name (SCRUM-718)."""
    before = datetime(2017, 12, 31, 12, tzinfo=UTC)
    with pytest.raises(ConditionsError, match=str(ARCHIVE_START)):
        _service().report(48.53, -122.95, before, before + timedelta(hours=6))


@pytest.mark.parametrize(
    ("start", "end", "message"),
    [
        (START.replace(tzinfo=None), END, "must carry a timezone"),
        (END, START, "must end after it starts"),
        (START, START + timedelta(days=8), "at most 7 days"),
    ],
)
def test_a_window_the_service_cannot_chop_is_refused(
    start: datetime, end: datetime, message: str
) -> None:
    with pytest.raises(ConditionsError, match=message):
        _service().report(48.53, -122.95, start, end)


def test_a_point_off_the_earth_is_refused() -> None:
    with pytest.raises(ConditionsError, match="not a point on earth"):
        _service().report(91, 0, START, END)
    with pytest.raises(ConditionsError, match="not a point on earth"):
        _service().report(0, 181, START, END)


def test_an_archived_request_cannot_end_in_the_future() -> None:
    future = AFTER + timedelta(days=1)
    with pytest.raises(ConditionsError, match="cannot end in the future"):
        _service().report(48.53, -122.95, AFTER, future, mode="archived")


def test_a_forecast_request_cannot_start_in_the_past() -> None:
    with pytest.raises(ConditionsError, match="cannot start in the past"):
        _service().report(48.53, -122.95, START, END, mode="forecast")


def test_the_offline_recording_refuses_a_window_it_does_not_cover() -> None:
    with pytest.raises(ConditionsError, match="offline recording covers"):
        _service().report(
            48.53,
            -122.95,
            datetime(2026, 10, 1, 10, tzinfo=UTC),
            datetime(2026, 10, 1, 12, tzinfo=UTC),
        )


def test_the_offline_recording_refuses_a_place_it_does_not_cover() -> None:
    with pytest.raises(ConditionsError, match="offline recording covers"):
        _service().report(43.0, -70.0, START, END)


def test_the_recording_refusal_names_its_days_once_for_both_models() -> None:
    """A stack on recordings says what it holds, once, not the index per model (SCRUM-910)."""
    with pytest.raises(ConditionsError) as refused:
        _service().report(
            48.53,
            -122.95,
            datetime(2026, 12, 9, 14, tzinfo=UTC),
            datetime(2026, 12, 9, 20, tzinfo=UTC),
        )
    message = str(refused.value)
    assert message.startswith("the offline recording covers 2026-11-07–2026-11-08 only")
    assert "2026-12-09 14:00–2026-12-09 20:00 UTC" in message
    assert message.count("2026-11-07–2026-11-08") == 1


def test_the_recording_index_is_read_or_refused(tmp_path: Path) -> None:
    with pytest.raises(ConditionsError, match="no weather recording"):
        RecordedSource(tmp_path).wind(HRRR.id, 48.5, -122.9, START.date(), END.date(), "archived")

    (tmp_path / "index.json").write_text("[]")
    with pytest.raises(ConditionsError, match="is not an object"):
        RecordedSource(tmp_path).wind(HRRR.id, 48.5, -122.9, START.date(), END.date(), "archived")

    (tmp_path / "index.json").write_text('{"recordings": []}')
    source = RecordedSource(tmp_path)
    with pytest.raises(ConditionsError, match="covers nothing"):
        source.current(CURRENT_STATIONS[0], START.date(), END.date())


def test_a_recording_whose_file_is_missing_is_refused(tmp_path: Path) -> None:
    (tmp_path / "index.json").write_text(
        json.dumps(
            {
                "recordings": [
                    {
                        "kind": "tide",
                        "detail": "9449880",
                        "start": "2026-11-07",
                        "end": "2026-11-08",
                        "file": "gone.json",
                    }
                ]
            }
        )
    )
    with pytest.raises(ConditionsError, match="gone.json is missing"):
        RecordedSource(tmp_path).tide(weather.TIDE_STATIONS[0], START.date(), END.date())


def test_the_wind_falls_back_to_gfs_and_says_so() -> None:
    source = FakeSource(wind_errors=(HRRR.id,))
    report = ConditionsService(source, clock=lambda: AFTER).report(48.53, -122.95, START, END)
    assert report.wind.provenance.source == GFS.label
    assert any("fell back to" in warning and "HRRR" in warning for warning in report.warnings)


def test_no_wind_source_answering_is_refused_with_every_reason() -> None:
    source = FakeSource(wind_errors=(HRRR.id, GFS.id))
    with pytest.raises(ConditionsError, match="no wind source answered"):
        ConditionsService(source, clock=lambda: AFTER).report(48.53, -122.95, START, END)


def test_one_station_closer_than_the_radius_is_used_with_a_warning(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(weather_service, "STATION_RADIUS_NM", 3.0)
    # Deception Pass is the only station within 3 nm of its own narrows.
    report = _service().report(48.40619, -122.64312, START, END)
    assert len(report.current.stations) == 1
    assert any("one station" in warning for warning in report.warnings)


def test_no_current_station_in_range_runs_with_zero_drift_and_a_warning() -> None:
    """SCRUM-1368: no station near the course is a warning, not a refusal."""
    source = FakeSource()
    report = ConditionsService(source, clock=lambda: AFTER).report(40.0, -40.0, START, END)
    assert report.current.stations == ()
    assert all(sample.drift_knots == 0.0 for sample in report.current.samples)
    assert any("Water current data is not available for this area." in w for w in report.warnings)
    assert any("assumes zero drift" in w for w in report.warnings)


def _nearest_station(latitude: float, longitude: float) -> weather.Station:
    """The station this point is planned from, which is the one a skip has to name."""
    return min(CURRENT_STATIONS, key=lambda station: weather._nearest(station, latitude, longitude))


def test_a_station_that_does_not_answer_is_skipped_with_a_warning() -> None:
    nearest = _nearest_station(48.46101, -122.95203)
    source = FakeSource(current_errors=(nearest.id,))
    report = ConditionsService(source, clock=lambda: AFTER).report(48.46101, -122.95203, START, END)
    assert len(report.current.stations) == 1
    assert any("was skipped" in warning for warning in report.warnings)


def test_the_current_field_answers_by_place_and_none_outside_the_stations() -> None:
    """SCRUM-958: a point reads the stations near it, not one blend for the whole course."""
    sample = CurrentSample(at=START, set_deg=90.0, drift_knots=2.0)
    wasp = weather.Station("PUG1721", "Wasp Passage narrows", 48.59247, -122.98957, 17)
    deception = weather.Station("PUG1701", "Deception Pass", 48.40619, -122.64312, 33)
    field = weather.PlaceCurrent(places=((wasp, (sample,)), (deception, (sample,))), radius_nm=20.0)

    at_wasp = field.at(48.59247, -122.98957, START)
    assert at_wasp is not None
    assert at_wasp.set_deg == pytest.approx(90.0)
    assert at_wasp.drift_knots == pytest.approx(2.0)
    assert [station.name for _, station, _ in field.near(48.59247, -122.98957)] == [
        "Wasp Passage narrows",
        "Deception Pass",
    ]
    # Halfway between the two, both answer; 13 nm apart, so each still holds some weight.
    between = field.at(48.49933, -122.816345, START)
    assert between is not None and between.set_deg == pytest.approx(90.0, abs=1.0)
    assert field.at(40.0, -40.0, START) is None
    assert "blended as vectors" in field.describe()


def test_the_nearer_station_outweighs_the_farther_one() -> None:
    """Distance is the weight: a station at the point is not one of two equal votes."""
    north = CurrentSample(at=START, set_deg=0.0, drift_knots=2.0)
    east = CurrentSample(at=START, set_deg=90.0, drift_knots=2.0)
    near = weather.Station("NEAR", "near", 48.50, -122.95, 1)
    far = weather.Station("FAR", "far", 48.60, -122.95, 1)
    field = weather.PlaceCurrent(places=((near, (north,)), (far, (east,))), radius_nm=20.0)

    blend = field.at(48.50, -122.95, START)
    assert blend is not None
    assert blend.set_deg < 10.0
    assert blend.drift_knots == pytest.approx(2.0, abs=0.05)


def test_a_plan_reads_each_station_at_the_bin_nearest_its_draft() -> None:
    """The bin is the water the keel is in, chosen per station from the recorded depths."""

    class Recording(FakeSource):
        def __init__(self) -> None:
            super().__init__()
            self.bins: dict[str, int] = {}

        def current(self, station: weather.Station, start: date, end: date) -> object:
            self.bins[station.id] = station.bin
            return super().current(station, start, end)

    source = Recording()
    report = ConditionsService(source, clock=lambda: AFTER).report(
        48.40619,
        -122.64312,
        START,
        END,
        points=[(48.40619, -122.64312), (48.59247, -122.98957)],
        draft_m=1.4,
    )

    assert source.bins == {"PUG1701": 33, "PUG1721": 17}
    assert len(report.current.stations) == 2
    assert report.current.places is not None
    assert report.current.places.at(48.59247, -122.98957, START) is not None


def test_a_report_point_no_station_reaches_runs_with_zero_drift() -> None:
    """A course may be near a station while the reported point is not (SCRUM-1368)."""
    report = ConditionsService(FakeSource(), clock=lambda: AFTER).report(
        40.0, -40.0, START, END, points=[(48.40619, -122.64312)]
    )
    assert report.current.stations != ()
    assert all(sample.drift_knots == 0.0 for sample in report.current.samples)
    assert any("assumes zero drift" in warning for warning in report.warnings)


def test_no_current_station_answering_runs_with_zero_drift_and_a_warning() -> None:
    """SCRUM-1368: no station answering for the window is a warning, not a refusal."""
    source = FakeSource(current_errors=tuple(station.id for station in CURRENT_STATIONS))
    report = ConditionsService(source, clock=lambda: AFTER).report(48.46101, -122.95203, START, END)
    assert report.current.stations == ()
    assert all(sample.drift_knots == 0.0 for sample in report.current.samples)
    assert any("assumes zero drift" in warning for warning in report.warnings)


def test_a_distant_tide_station_is_used_with_a_warning(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(weather_parse, "TIDE_RADIUS_NM", 1.0)
    report = _service().report(48.53, -122.95, START, END)
    assert report.tide is not None
    assert any("treat the height" in warning for warning in report.warnings)


def test_with_no_tide_station_there_is_no_tide(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(weather_parse, "TIDE_STATIONS", ())
    report = _service().report(48.53, -122.95, START, END)
    assert report.tide is None


def test_wind_is_interpolated_the_short_way_round_the_compass() -> None:
    samples = (
        WindSample(at=datetime(2026, 11, 7, tzinfo=UTC), from_deg=350.0, knots=10.0),
        WindSample(at=datetime(2026, 11, 7, 2, tzinfo=UTC), from_deg=10.0, knots=14.0),
    )
    halfway = _wind_at(samples, datetime(2026, 11, 7, 1, tzinfo=UTC))
    assert halfway.from_deg == pytest.approx(0.0)
    assert halfway.knots == pytest.approx(12.0)
    assert _wind_at(samples, datetime(2026, 11, 7, 3, tzinfo=UTC)).knots == 14.0
    assert _wind_at(samples, datetime(2026, 11, 6, tzinfo=UTC)).knots == 10.0


def test_current_is_interpolated_as_a_vector_not_two_angles() -> None:
    samples = (
        CurrentSample(at=datetime(2026, 11, 7, tzinfo=UTC), set_deg=0.0, drift_knots=2.0),
        CurrentSample(at=datetime(2026, 11, 7, 2, tzinfo=UTC), set_deg=90.0, drift_knots=2.0),
    )
    halfway = _current_at(samples, datetime(2026, 11, 7, 1, tzinfo=UTC))
    assert halfway.set_deg == pytest.approx(45.0)
    # Equal weights on two 2 kn vectors at right angles leave 2/sqrt(2) kn, not 2 kn.
    assert halfway.drift_knots == pytest.approx(1.41, abs=0.01)
    # A current that reverses is zero at the turn, not a 180° jump through the compass.
    turned = _current_at(
        (
            CurrentSample(at=datetime(2026, 11, 7, tzinfo=UTC), set_deg=0.0, drift_knots=2.0),
            CurrentSample(at=datetime(2026, 11, 7, 2, tzinfo=UTC), set_deg=180.0, drift_knots=2.0),
        ),
        datetime(2026, 11, 7, 1, tzinfo=UTC),
    )
    assert turned.drift_knots == pytest.approx(0.0)


def test_the_age_of_a_copy_is_measured_from_its_retrieval() -> None:
    provenance = Provenance(
        source="s",
        mode="forecast",
        detail="d",
        resolution_km=3.0,
        retrieved_at=AFTER,
    )
    assert provenance.age_hours(AFTER + timedelta(hours=2)) == 2.0


def test_the_live_source_builds_the_queries_the_services_document() -> None:
    calls: list[tuple[str, dict[str, object]]] = []

    def transport(url: str, params: dict[str, object], *, timeout: float | None = None) -> object:
        calls.append((url, params))
        return WIND

    source = LiveSource(transport=transport)
    source.wind(HRRR.id, 48.53, -122.95, date(2026, 11, 7), date(2026, 11, 8), "archived")
    source.wind(HRRR.id, 48.53, -122.95, date(2026, 12, 6), date(2026, 12, 7), "forecast")
    source.current(CURRENT_STATIONS[0], date(2026, 11, 7), date(2026, 11, 8))
    source.tide(weather.TIDE_STATIONS[0], date(2026, 11, 7), date(2026, 11, 8))
    source.waves(48.53, -122.95, date(2026, 11, 7), date(2026, 11, 8))

    archive_url, archive = calls[0]
    assert archive_url == weather.OPEN_METEO_ARCHIVE
    assert archive["start_date"] == "2026-11-07"
    assert archive["end_date"] == "2026-11-08"
    assert archive["models"] == HRRR.id
    assert archive["wind_speed_unit"] == "kn"
    assert archive["hourly"] == "wind_speed_10m,wind_direction_10m"
    assert calls[1][0] == weather.OPEN_METEO_FORECAST

    coops_url, current = calls[2]
    assert coops_url == weather.COOPS
    assert current["product"] == "currents_predictions"
    assert current["station"] == CURRENT_STATIONS[0].id
    assert current["bin"] == CURRENT_STATIONS[0].bin
    assert current["begin_date"] == "20261107"
    assert calls[3][1]["datum"] == "MLLW"
    assert calls[3][1]["station"] == "9449880"

    marine_url, waves = calls[4]
    assert marine_url == weather.OPEN_METEO_MARINE
    assert waves["hourly"] == "wave_height,wave_period,wave_direction"
    assert waves["models"] == weather.WAVE_MODEL.id
    assert waves["start_date"] == "2026-11-07"


def test_a_transport_failure_becomes_a_sentence(monkeypatch: pytest.MonkeyPatch) -> None:
    async def boom(self: object, url: str, params: dict[str, object], **rest: object) -> object:
        raise httpx.ConnectError("no route to host")

    monkeypatch.setattr(WeatherClient, "get_json", boom)
    with pytest.raises(ConditionsError, match="could not read"):
        weather.PackageTransport()("https://example.invalid/conditions", {})


def test_a_spent_quota_passes_through_the_transport(monkeypatch: pytest.MonkeyPatch) -> None:
    """The route needs the package's own quota error, with its reset, not a transport sentence."""
    reset = datetime(2026, 12, 6, 22, tzinfo=UTC)

    async def spent(self: object, url: str, params: dict[str, object], **rest: object) -> object:
        raise QuotaExceededError("limit reached", reset_at=reset)

    monkeypatch.setattr(WeatherClient, "get_json", spent)
    with pytest.raises(QuotaExceededError) as raised:
        weather.PackageTransport()("https://example.invalid/conditions", {})
    assert raised.value.reset_at == reset


@pytest.mark.parametrize("reset", [None, datetime(2026, 12, 6, 22, tzinfo=UTC)])
def test_a_spent_quota_is_a_503_naming_its_reset(reset: datetime | None) -> None:
    class Spent(FakeSource):
        def wind(
            self, model: str, latitude: float, longitude: float, start: date, end: date, mode: str
        ) -> object:
            raise QuotaExceededError("limit reached", reset_at=reset)

    service = ConditionsService(Spent(), clock=lambda: AFTER)
    app = create_app(Settings(environment="test"), conditions=service, url="sqlite:///:memory:")
    response = TestClient(app).get(
        "/v1/conditions",
        params={
            "latitude": 48.53,
            "longitude": -122.95,
            "start": "2026-11-07T10:00:00Z",
            "end": "2026-11-08T18:00:00Z",
        },
    )

    assert response.status_code == 503
    detail = response.json()["detail"]
    assert detail.startswith("Open-Meteo request limit reached")
    if reset is not None:
        assert reset.isoformat() in detail
    else:
        assert "resets at" not in detail


def test_a_near_future_window_goes_to_the_forecast_source() -> None:
    """Auto mode chooses the forecast for a future window; offline that is a named refusal."""
    start = AFTER + timedelta(days=1)
    with pytest.raises(ConditionsError, match="offline recording covers"):
        _service(now=AFTER).report(48.53, -122.95, start, start + timedelta(hours=6))


def test_a_current_hour_without_a_complete_vector_is_dropped() -> None:
    payload = {
        "current_predictions": {
            "cp": [
                {
                    "Velocity_Major": None,
                    "meanFloodDir": 1,
                    "meanEbbDir": 2,
                    "Time": "2026-11-07 00:00",
                },
                {
                    "Velocity_Major": 1.5,
                    "meanFloodDir": 10,
                    "meanEbbDir": 190,
                    "Time": "2026-11-07 01:00",
                },
            ]
        }
    }
    samples = parse_currents(payload, CURRENT_STATIONS[0])
    assert [sample.drift_knots for sample in samples] == [1.5]
    assert samples[0].set_deg == 10.0


def test_a_tide_hour_without_a_height_is_dropped() -> None:
    payload = {
        "predictions": [
            {"t": "2026-11-07 00:00", "v": ""},
            {"t": "2026-11-07 01:00", "v": "6.0"},
        ]
    }
    assert [sample.height_m for sample in parse_tide(payload)] == [1.829]


def test_the_recorded_waves_are_a_land_cell_reported_as_policy() -> None:
    """The 0.25° cell over the San Juans answers 0.0 m every hour; the hours survive the parser
    and the service attaches the land-cell warning (SCRUM-696)."""
    samples = parse_waves(WAVES)
    assert samples
    assert all(sample.height_m == 0 for sample in samples)

    report = ConditionsService(FakeSource(waves=WAVES), clock=lambda: AFTER).report(
        48.53, -122.95, START, START + timedelta(hours=6)
    )
    assert report.waves is not None
    assert any("land cell with no sea point" in warning for warning in report.warnings)
    assert not any("waves are not shown" in warning for warning in report.warnings)


def test_waves_parse_into_hours_and_keep_a_missing_period_missing() -> None:
    payload = {
        "hourly": {
            "time": ["2026-11-07T00:00", "2026-11-07T01:00", "2026-11-07T02:00"],
            "wave_height": [0.4, 0.9, None],
            "wave_period": [5.5, None, 6.0],
            "wave_direction": [200, None, 214.2],
        }
    }
    samples = parse_waves(payload)
    assert samples == (
        WaveSample(
            at=datetime(2026, 11, 7, tzinfo=UTC), height_m=0.4, period_s=5.5, direction_deg=200.0
        ),
        WaveSample(
            at=datetime(2026, 11, 7, 1, tzinfo=UTC), height_m=0.9, period_s=None, direction_deg=None
        ),
    )


def test_waves_with_no_usable_hours_are_refused() -> None:
    with pytest.raises(ConditionsError, match="no usable hours"):
        parse_waves(
            {"hourly": {"time": [], "wave_height": [], "wave_period": [], "wave_direction": []}}
        )


def test_the_recording_answers_every_station_the_table_names() -> None:
    """SCRUM-969: an offline plan reads a current at each pass, not only at the old station."""
    source = RecordedSource(FIXTURES)
    for station in currents.load().stations:
        bin_ = station.bin_for(2.13)
        asked = weather.Station(
            station.id, station.name, station.latitude, station.longitude, bin_.number
        )
        assert source.current(asked, START.date(), END.date()), station.id


def test_the_recording_refuses_waves_outside_the_weekend_it_covers() -> None:
    with pytest.raises(ConditionsError, match="has no waves at 48.53"):
        RecordedSource(FIXTURES).waves(48.53, -122.95, date(2026, 12, 1), date(2026, 12, 2))


def test_a_wave_payload_with_no_usable_hours_is_not_shown() -> None:
    """An empty series is still refused rather than drawn as a flat sea (SCRUM-696)."""
    source = FakeSource(
        waves={"hourly": {"time": [], "wave_height": [], "wave_period": [], "wave_direction": []}}
    )
    report = ConditionsService(source, clock=lambda: AFTER).report(
        48.53, -122.95, START, START + timedelta(hours=6)
    )

    assert report.waves is None
    assert any(
        warning.startswith("waves are not shown") and "no usable hours" in warning
        for warning in report.warnings
    )


def test_a_wave_series_travels_as_reference_only_never_as_a_plan_input() -> None:
    source = FakeSource(
        waves={
            "hourly": {
                "time": ["2026-11-07T10:00"],
                "wave_height": [0.6],
                "wave_period": [6.0],
                "wave_direction": [190],
            }
        }
    )
    report = ConditionsService(source, clock=lambda: AFTER).report(
        48.53, -122.95, START, START + timedelta(hours=6)
    )
    assert report.waves is not None
    assert report.waves.provenance.resolution_km == 25.0
    assert report.waves.provenance.mode == "archived"
    assert report.waves.samples[0].height_m == 0.6
    assert any("shown for reference only" in warning for warning in report.warnings)


def test_a_series_is_sampled_at_a_moment_and_knows_its_ends() -> None:
    """A plan asks the series for an hour, and is told whether that hour is actually covered."""
    series = conditions_series(
        (
            WindSample(at=START, from_deg=90.0, knots=10.0),
            WindSample(at=START + timedelta(hours=2), from_deg=90.0, knots=14.0),
        ),
        (
            CurrentSample(at=START, set_deg=0.0, drift_knots=1.0),
            CurrentSample(at=START + timedelta(hours=2), set_deg=0.0, drift_knots=3.0),
        ),
    )
    assert series.covers(START + timedelta(hours=1)) is True
    assert series.covers(START - timedelta(seconds=1)) is False
    assert series.covers(START + timedelta(hours=3)) is False
    sample = series.at(START + timedelta(hours=1))
    assert sample.wind_knots == pytest.approx(12.0)
    assert sample.current_drift_knots == pytest.approx(2.0)


def test_a_series_is_ordered_and_refuses_what_cannot_be_walked() -> None:
    """A client's samples are sorted, and one with no hours or a naive time is refused by name."""
    late = WindSample(at=START + timedelta(hours=1), from_deg=90.0, knots=12.0)
    early = WindSample(at=START, from_deg=90.0, knots=10.0)
    current = CurrentSample(at=START, set_deg=0.0, drift_knots=0.5)
    series = conditions_series((late, early), (current,))
    assert [sample.knots for sample in series.wind] == [10.0, 12.0]
    with pytest.raises(ConditionsError, match="at least one wind and one current"):
        conditions_series((), (current,))
    with pytest.raises(ConditionsError, match="timezone"):
        conditions_series(
            (early,),
            (CurrentSample(at=datetime(2026, 11, 7), set_deg=0.0, drift_knots=0.5),),
        )


def test_a_probe_reads_the_wind_alone_and_splits_a_window_that_spans_now() -> None:
    """SCRUM-1082: a probe asks for wind only, over the same hours the report would read."""
    service = ConditionsService(FakeSource(), clock=lambda: datetime(2026, 11, 7, 12, tzinfo=UTC))

    wind = service.wind_series(48.5, -122.9, START, END)

    assert wind.samples[0].at == datetime(2026, 11, 7, tzinfo=UTC)
    assert wind.samples[-1].at == datetime(2026, 11, 8, 23, tzinfo=UTC)
    # The window spans this moment, so its wind is the archive joined to the forecast, exactly as
    # the report's own wind is: a probe cannot read a different hour than the gun's reading.
    assert "reconstruction" in wind.provenance.detail
