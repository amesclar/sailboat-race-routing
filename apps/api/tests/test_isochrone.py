"""The isochrone router: the expansion, the current, the discretisation and every refusal.

The synthetic fields are the acceptance criteria SCRUM-642 names — a uniform field, a
favourable band and an adverse one — and the golden route at the end runs on the recorded
weekend committed under `fixtures/weather/`, so a change to the router is visible against a
real forecast rather than only against a field written to make it pass.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from app.evaluate import Conditions, distance_nm
from app.isochrone import (
    CELL_DEG,
    HEADINGS_DEG,
    Route,
    RouteError,
    expand,
)
from app.polars import PolarTable, generic_j120
from app.weather import CURRENT_STATIONS, conditions_series, parse_currents, parse_wind

FIXTURES = Path(__file__).resolve().parents[3] / "fixtures" / "weather"
RECORDING = FIXTURES / "readings" / "2026-11-07-san-juan"

START = datetime(2026, 11, 7, 12, 0, tzinfo=UTC)
POLAR = PolarTable.from_points(generic_j120())

# A four-mile leg due east from Puget Sound, and the latitude a band can sit on.
BEGIN = (48.0, -122.0)
END = (48.0, -121.9)

# A band's edge: half a cell north of the track. A current setting east then reaches the
# boat a cell north of the line, and one setting west has to be sailed against to get there.
BAND_EDGE = 48.005

# A polar that knows nothing about making way, for the refusal a dead calm is.
DEAD_CALM = PolarTable.from_points((twa, tws, 0.0) for twa in (60.0, 120.0) for tws in (6.0, 12.0))


def _payload(name: str) -> object:
    return json.loads((RECORDING / name).read_text())


class Fixed:
    """One wind and one current everywhere, for the uniform field."""

    def __init__(self, conditions: Conditions) -> None:
        self.conditions = conditions

    def at(self, latitude: float, longitude: float, moment: datetime) -> Conditions:
        return self.conditions


class Band:
    """A current that sets within a latitude band, and nothing outside it."""

    def __init__(self, *, edge: float, set_to: float, drift: float) -> None:
        self.edge = edge
        self.set_to = set_to
        self.drift = drift
        self.inside: list[tuple[float, float]] = []

    def at(self, latitude: float, longitude: float, moment: datetime) -> Conditions:
        inside = latitude >= self.edge
        if inside:
            self.inside.append((latitude, longitude))
        return Conditions(
            wind_from_deg=0.0,
            wind_knots=12.0,
            current_set_deg=self.set_to if inside else 0.0,
            current_drift_knots=self.drift if inside else 0.0,
        )


class Recorded:
    """The recorded weekend, read as a field that does not vary with place."""

    def __init__(self) -> None:
        series = conditions_series(
            parse_wind(_payload("wind-hrrr.json")),
            parse_currents(
                _payload("currents-PUG1703.json"),
                next(station for station in CURRENT_STATIONS if station.id == "PUG1703"),
            ),
        )
        self.series = series

    def at(self, latitude: float, longitude: float, moment: datetime) -> Conditions:
        return self.series.at(moment)


def _calm() -> Conditions:
    """A northerly of 12 knots and no current: the boat's own speed alone."""
    return Conditions(
        wind_from_deg=0.0, wind_knots=12.0, current_set_deg=0.0, current_drift_knots=0.0
    )


def test_a_uniform_field_keeps_the_route_on_the_direct_line() -> None:
    """No current, no gradient: the frontier follows the line, within the cells it is kept in."""
    route = expand(BEGIN, END, POLAR, Fixed(_calm()), starts_at=START)
    direct = distance_nm(BEGIN, END)
    assert route.distance_nm == pytest.approx(direct, rel=0.05)
    assert all(abs(position.latitude - 48.0) <= 2 * CELL_DEG for position in route.positions)
    assert route.positions[0].latitude == 48.0
    assert route.positions[-1].arrived_at == route.arrived_at
    assert route.duration_seconds == pytest.approx((route.arrived_at - START).total_seconds())
    assert distance_nm((route.positions[-1].latitude, route.positions[-1].longitude), END) <= (0.25)


def test_a_favourable_band_pulls_the_route_into_it_and_saves_time() -> None:
    """A current setting with the boat in a northern band is worth the detour into it."""
    uniform = expand(BEGIN, END, POLAR, Fixed(_calm()), starts_at=START)
    band = Band(edge=BAND_EDGE, set_to=90.0, drift=4.0)
    helped = expand(BEGIN, END, POLAR, band, starts_at=START)
    assert max(position.latitude for position in helped.positions) >= BAND_EDGE
    assert helped.arrived_at < uniform.arrived_at
    # The detour north is sailed, so the distance is longer and the arrival earlier: that is
    # the whole disagreement between the shortest line and the fastest one.
    assert helped.distance_nm > uniform.distance_nm


def test_an_adverse_band_keeps_the_route_out_of_it() -> None:
    """A band setting against the boat is paid for on every step, so it is not entered."""
    band = Band(edge=BAND_EDGE, set_to=270.0, drift=6.0)
    route = expand(BEGIN, END, POLAR, band, starts_at=START)
    assert max(position.latitude for position in route.positions) < BAND_EDGE


def test_the_same_inputs_reproduce_the_same_route() -> None:
    """Deterministic: no wall clock and no randomness, so two calls are the same route."""
    first = expand(BEGIN, END, POLAR, Fixed(_calm()), starts_at=START)
    second = expand(BEGIN, END, POLAR, Fixed(_calm()), starts_at=START)
    assert first == second
    assert len(HEADINGS_DEG) == 24
    assert HEADINGS_DEG[0] == 0.0


def test_the_polar_edge_is_flagged_not_priced_as_known() -> None:
    """40 knots of wind is off the seed's 4–20 knot grid: the edge speed, and a warning."""
    route = expand(
        BEGIN,
        END,
        POLAR,
        Fixed(
            Conditions(
                wind_from_deg=0.0,
                wind_knots=40.0,
                current_set_deg=0.0,
                current_drift_knots=0.0,
            )
        ),
        starts_at=START,
    )
    assert any("polar's edge" in warning for warning in route.warnings)
    assert any("frontier expansion" in warning for warning in route.warnings)


def test_a_finish_the_frontier_cannot_reach_is_refused() -> None:
    """A long leg with one step is refused by name rather than given a made-up arrival."""
    with pytest.raises(RouteError, match="did not reach the finish within 1 steps"):
        expand(BEGIN, END, POLAR, Fixed(_calm()), starts_at=START, max_steps=1)


def test_a_frontier_that_cannot_move_is_refused() -> None:
    """A dead calm is a frontier that goes nowhere, and it is refused rather than returned."""
    with pytest.raises(RouteError, match="could not move"):
        expand(BEGIN, END, DEAD_CALM, Fixed(_calm()), starts_at=START)
    with pytest.raises(RouteError, match="could not move"):
        expand(BEGIN, END, POLAR, Fixed(_calm()), starts_at=START, step_seconds=0.05)


@pytest.mark.parametrize(
    ("start", "message"),
    [
        ((94.0, -122.0), "latitude 94 is outside -90–90°"),
        ((48.0, -190.0), "longitude -190 is outside -180–180°"),
        ((float("nan"), -122.0), "is not a finite number"),
    ],
)
def test_a_start_that_is_not_a_place_on_earth_is_refused(
    start: tuple[float, float], message: str
) -> None:
    """A point off the earth, or not a number at all, is named rather than routed from."""
    with pytest.raises(RouteError, match=message):
        expand(start, END, POLAR, Fixed(_calm()), starts_at=START)


def test_a_finish_that_is_not_a_place_on_earth_is_refused() -> None:
    """The finish is checked the same way, and named as the finish."""
    with pytest.raises(RouteError, match="the finish's latitude inf is not a finite number"):
        expand(BEGIN, (float("inf"), -122.0), POLAR, Fixed(_calm()), starts_at=START)
    with pytest.raises(RouteError, match="the finish's longitude 181 is outside"):
        expand(BEGIN, (48.0, 181.0), POLAR, Fixed(_calm()), starts_at=START)


def test_a_start_without_a_timezone_is_refused() -> None:
    """A naive start is refused: every time in the plan follows from it and is compared in UTC."""
    with pytest.raises(RouteError, match="must carry a timezone"):
        expand(
            BEGIN,
            END,
            POLAR,
            Fixed(_calm()),
            starts_at=datetime(2026, 11, 7, 12, 0),
        )


@pytest.mark.parametrize("step", [0.0, -300.0, float("inf")])
def test_a_step_that_is_not_a_positive_interval_is_refused(step: float) -> None:
    """A step of nothing, a negative step and an infinite one are all refused by value."""
    with pytest.raises(RouteError, match="must be a positive number of seconds"):
        expand(BEGIN, END, POLAR, Fixed(_calm()), starts_at=START, step_seconds=step)


def test_a_step_limit_below_one_is_refused() -> None:
    """A limit that allows no step at all is a mistake, not a route of zero steps."""
    with pytest.raises(RouteError, match="must be at least one step"):
        expand(BEGIN, END, POLAR, Fixed(_calm()), starts_at=START, max_steps=0)


def test_the_same_mark_twice_is_refused() -> None:
    """A course that names one mark twice has no leg, so it is refused rather than routed."""
    with pytest.raises(RouteError, match="the same mark"):
        expand(BEGIN, (48.0, -122.0), POLAR, Fixed(_calm()), starts_at=START)


def test_the_recorded_weekend_gives_the_golden_route() -> None:
    """The committed recording is a real forecast: the route it plans is the golden one."""
    field = Recorded()
    begin = (48.53, -122.98)
    finish = (48.53, -122.92)
    route = expand(begin, finish, POLAR, field, starts_at=START)
    assert isinstance(route, Route)
    # The recording is a real forecast of a light-air afternoon, so the golden figures are
    # the numbers this route was measured at: 2.404 nm over seven five-minute steps.
    assert route.distance_nm == pytest.approx(2.404, abs=0.02)
    assert route.duration_seconds == pytest.approx(2100.0, abs=1.0)
    assert len(route.positions) == 8
    assert route.positions[-1].arrived_at > START
    assert distance_nm((route.positions[-1].latitude, route.positions[-1].longitude), finish) <= (
        0.25
    )
    assert expand(begin, finish, POLAR, field, starts_at=START) == route
    # The recorded air is light enough that the polar's grid ends above it, and the warning
    # says so rather than letting the clamped speed read as a prediction.
    assert any("polar's edge" in warning for warning in route.warnings)
