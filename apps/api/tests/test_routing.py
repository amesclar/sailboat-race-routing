"""The isochrone frontier: the direct line, a band it enters, a band it avoids, a headland it goes
round, and every refusal.

The polar here is flat — six knots on every heading — on purpose. These tests are about geometry and
current, and a hull that cares where it points would hide the thing under test behind a tack.
"""

from __future__ import annotations

import math
import time
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import pytest

from app.constraints import RoundMark, check
from app.evaluate import DEFAULT_RULES, Conditions, ConditionsAt, SailRule
from app.polars import PolarTable, generic_j120
from app.routing import (
    ROUNDING_GAP_NM,
    HeldField,
    PlaceField,
    ProbeField,
    Route,
    RoutedCourse,
    SeriesField,
    WindProbe,
    route,
    route_course,
    route_plan,
    shortest_step_seconds,
    step_for_speed,
)
from app.weather import CurrentSample, WindSample, conditions_series

START_AT = datetime(2026, 11, 7, 16, 0, tzinfo=UTC)

# Two miles due east along 48°N: 0.05° of longitude is 3' of latitude scaled by cos(48°).
START = ("Start", 48.0, -122.0)
FINISH = ("Finish", 48.0, -121.95)

FLAT = PolarTable.from_points(
    (twa, tws, 6.0) for twa in (45.0, 90.0, 135.0, 180.0) for tws in (5.0, 10.0, 20.0)
)

# A northerly at 10 knots, no current: the beam reach the detail below is measured on.
CALM = Conditions(wind_from_deg=0.0, wind_knots=10.0, current_set_deg=90.0, current_drift_knots=0.0)

# A mark on the same line as the others: the second leg of a three-mark course is beam-on too.
MIDDLE = ("Middle", 48.0, -121.975)


def candidates_sentence(warnings: tuple[str, ...]) -> int:
    """How many candidate readings the route says sat outside the polar's grid."""
    for warning in warnings:
        if "outside the polar's grid" in warning:
            return int(warning.split()[0])
    return 0


def _offsets(latitude: float, longitude: float) -> tuple[float, float]:
    """Northing and easting in nautical miles from the fixture's start, flat over two miles."""
    return (latitude - 48.0) * 60.0, (longitude + 122.0) * 60.0 * math.cos(math.radians(48.0))


@dataclass(frozen=True)
class Patch:
    """A current over one rectangle of the course, and slack water outside it.

    The test field the acceptance criteria are written against: a band the route can be tempted by
    or steered around, with nothing else varying, so what the route did is the only explanation for
    where it went.
    """

    set_deg: float
    drift: float
    west_nm: float
    east_nm: float
    south_nm: float
    north_nm: float

    def at(self, latitude: float, longitude: float, moment: datetime) -> Conditions:
        """The band's current inside the rectangle, slack water outside it."""
        northing, easting = _offsets(latitude, longitude)
        inside = (
            self.west_nm <= easting <= self.east_nm and self.south_nm <= northing <= self.north_nm
        )
        return Conditions(
            wind_from_deg=CALM.wind_from_deg,
            wind_knots=CALM.wind_knots,
            current_set_deg=self.set_deg,
            current_drift_knots=self.drift if inside else 0.0,
        )

    def describe(self) -> str:
        """A test field says it is one; nothing here is a forecast."""
        return "conditions: a test patch, not a forecast"


@dataclass(frozen=True)
class Headland:
    """A rectangle of invented land across the fixture's water, and nothing else.

    The grid is the test's own rather than the GLOBE asset: `route` reads the land it is given, so
    the detour is the only thing that can explain where the line went.
    """

    west_nm: float = 0.7
    east_nm: float = 1.3
    south_nm: float = -0.3
    north_nm: float = 0.3
    source: str = "GLOBE v1.0 test rectangle (invented land, not chart data)"
    retrieved_at: datetime = datetime(2026, 12, 8, tzinfo=UTC)

    def is_land(self, latitude: float, longitude: float) -> bool:
        """Whether a position is inside the rectangle, in the fixture's own nautical miles."""
        northing, easting = _offsets(latitude, longitude)
        return (
            self.west_nm <= easting <= self.east_nm and self.south_nm <= northing <= self.north_nm
        )


def test_a_polar_with_no_speed_cannot_be_stepped() -> None:
    """A boat that makes no speed at all has no step the grid could record (SCRUM-925)."""
    still = PolarTable.from_points((twa, tws, 0.0) for twa in (45.0, 180.0) for tws in (5.0, 20.0))
    with pytest.raises(ValueError, match="no speed above 0 kn"):
        shortest_step_seconds(still)


# A table that makes 10 kn on a reach and 4 kn on a run. Its fastest cell is 36 s, and the leg
# below is sailed at 4 kn, which needs 90 s (SCRUM-1080).
SLOW_RUN = PolarTable.from_points(
    [(45.0, 20.0, 10.0), (90.0, 20.0, 10.0), (135.0, 20.0, 6.0), (180.0, 20.0, 4.0)]
)
SLOW_START = ("Start", 48.0, -122.0)
SLOW_FINISH = ("Finish", 47.95, -122.0)


def test_a_step_is_sized_by_the_speed_the_leg_is_sailed_at() -> None:
    """The polar's fastest cell is the floor; the leg's own speed is what the step answers."""
    assert step_for_speed(4.0) == 90.0
    assert step_for_speed(5.811) == 62.0
    with pytest.raises(ValueError, match="cannot plan a step"):
        step_for_speed(0.0)


def test_a_leg_slower_than_the_polars_fastest_cell_still_routes() -> None:
    """At 36 s every arrival lands in a claimed cell, so the frontier ends on its second step.

    The leg is sailed at 4 kn and needs a 90 s step for one 0.1 NM cell. A step sized by the polar's
    fastest cell cannot move the search at all (SCRUM-1080).
    """
    assert shortest_step_seconds(SLOW_RUN) == 36.0
    plan = route_plan(
        [SLOW_START, SLOW_FINISH], SLOW_RUN, HeldField(CALM), DEFAULT_RULES, starts_at=START_AT
    )
    assert len(plan.legs) == 1
    assert len(plan.legs[0].points) > 2
    assert plan.legs[0].distance_nm > 3.0


# A leg due north against a south-setting current: the table's 52° edge makes 7.4 kn in 10 kn of
# wind, so the boat makes 7.3 and 4.3 over the ground — 0.06 NM of a 0.1 NM cell in a 50 s step.
FOUL_START = ("Start", 48.0, -122.0)
FOUL_FINISH = ("Finish", 48.03, -122.0)
FOUL = Conditions(
    wind_from_deg=0.0, wind_knots=10.0, current_set_deg=180.0, current_drift_knots=3.0
)
J120 = PolarTable.from_points(generic_j120())


def test_a_leg_sailed_into_the_current_still_routes() -> None:
    """The step answers for the ground speed, not the boat's speed through the water (SCRUM-1084).

    A heading that fights the current covers 0.06 NM of a cell in a step sized at the boat's speed.
    The search drops such a candidate as dominated, the frontier ends and the leg is refused — which
    refused every leg that sails up-current, the climb north off Salmon Bank against a
    south-setting tide among them.
    """
    assert step_for_speed(7.281) == 50.0
    assert step_for_speed(4.281) == 85.0
    # The step a plan asks for is the walk's 5 s; the route lifts it to what the grid can record.
    plan = route_plan(
        [FOUL_START, FOUL_FINISH],
        J120,
        HeldField(FOUL),
        DEFAULT_RULES,
        starts_at=START_AT,
        step_seconds=5.0,
    )
    assert len(plan.legs) == 1
    assert plan.legs[0].distance_nm > 1.8
    assert plan.legs[0].points[-1].latitude == pytest.approx(FOUL_FINISH[1], abs=1e-6)
    # The current is read, not assumed away: the same leg in slack water arrives sooner.
    slack = route_plan(
        [FOUL_START, FOUL_FINISH],
        J120,
        HeldField(Conditions(0.0, 10.0, 180.0, 0.0)),
        DEFAULT_RULES,
        starts_at=START_AT,
        step_seconds=5.0,
    )
    assert slack.arrived_at < plan.arrived_at


def test_a_current_that_cancels_the_beats_step_still_plans_the_leg() -> None:
    """A current at least as fast as the boat's slowest heading leaves that heading no step.

    No step moves a heading that makes no ground, so the leg is stepped at the boat's own speed and
    searched on the headings that do make ground — here a run the current carries north — rather
    than refusing a course a crew can sail (SCRUM-1084).
    """
    carried = Conditions(
        wind_from_deg=180.0, wind_knots=10.0, current_set_deg=0.0, current_drift_knots=9.0
    )
    plan = route_plan(
        [FOUL_START, FOUL_FINISH],
        J120,
        HeldField(carried),
        DEFAULT_RULES,
        starts_at=START_AT,
        step_seconds=5.0,
    )
    assert plan.legs[0].distance_nm > 1.8
    assert plan.legs[0].points[-1].latitude == pytest.approx(FOUL_FINISH[1], abs=1e-6)


def test_a_leg_the_polar_gives_no_speed_to_is_refused_by_name() -> None:
    """A table with nothing at the leg's angle cannot be stepped, and says so (SCRUM-1084)."""
    standing = PolarTable.from_points(
        (twa, tws, 0.0 if twa == 180.0 else 6.0)
        for twa in (45.0, 90.0, 180.0)
        for tws in (10.0, 20.0)
    )
    south = [("Start", 48.0, -122.0), ("Finish", 47.95, -122.0)]
    with pytest.raises(ValueError, match="the frontier cannot advance"):
        route_plan(
            south,
            standing,
            HeldField(Conditions(0.0, 10.0, 180.0, 0.0)),
            DEFAULT_RULES,
            starts_at=START_AT,
            step_seconds=5.0,
        )


def test_a_step_that_cannot_leave_a_cell_is_refused_by_name() -> None:
    """A 5 s step in a 0.1 NM grid stays in its cell, so the frontier never moves (SCRUM-925)."""
    with pytest.raises(ValueError, match="the frontier cannot advance"):
        route(START, FINISH, FLAT, HeldField(CALM), starts_at=START_AT, step_seconds=5.0)


def test_a_calm_uniform_field_follows_the_direct_line() -> None:
    """The first acceptance criterion: no current, nothing to gain, so the line is direct."""
    result = route(START, FINISH, FLAT, HeldField(CALM), starts_at=START_AT)

    assert result.points[0].latitude == START[1]
    assert result.points[-1].latitude == FINISH[1]
    assert result.points[-1].longitude == pytest.approx(FINISH[2])
    # The line runs along 48°N, so cross-track deviation is just the northing of each point.
    worst = max(abs(_offsets(point.latitude, point.longitude)[0]) for point in result.points[1:-1])
    assert worst < 0.02
    assert result.distance_nm == pytest.approx(2.007, abs=0.01)
    # Two miles at six knots is 1204 seconds; the grid's own coarseness is worth a few seconds.
    assert 1180 < result.duration_seconds < 1230
    assert result.arrived_at > START_AT


def test_a_favourable_band_pulls_the_route_into_it() -> None:
    """The second acceptance criterion, the half that pays: the route goes where the water helps."""
    patch = Patch(set_deg=90.0, drift=2.0, west_nm=0.6, east_nm=1.4, south_nm=0.1, north_nm=0.5)
    result = route(START, FINISH, FLAT, patch, starts_at=START_AT)

    inside = [
        point
        for point in result.points[1:-1]
        if 0.1 <= _offsets(point.latitude, point.longitude)[0] <= 0.5
        and 0.6 <= _offsets(point.latitude, point.longitude)[1] <= 1.4
    ]
    assert inside, "the route stayed out of a band pushing it towards the finish"
    calm = route(START, FINISH, FLAT, HeldField(CALM), starts_at=START_AT)
    assert result.duration_seconds < calm.duration_seconds
    assert result.points[-1].arrived_at < calm.points[-1].arrived_at


def test_an_adverse_band_pushes_the_route_around_it() -> None:
    """The second acceptance criterion, the half that costs: the route refuses the foul water."""
    patch = Patch(set_deg=270.0, drift=2.0, west_nm=0.6, east_nm=1.4, south_nm=-0.2, north_nm=0.2)
    result = route(START, FINISH, FLAT, patch, starts_at=START_AT)

    inside = [
        point
        for point in result.points[1:-1]
        if -0.2 <= _offsets(point.latitude, point.longitude)[0] <= 0.2
        and 0.6 <= _offsets(point.latitude, point.longitude)[1] <= 1.4
    ]
    assert not inside, "the route sailed through the band setting against it"
    # Sailing around it is slower than a calm run and faster than straight through the foul patch.
    straight_through = 0.8 / 4.0 + 1.2 / 6.0  # hours: 0.8 NM at 4 kn, the rest at 6
    assert result.duration_seconds < straight_through * 3600


def test_the_same_inputs_give_the_same_route() -> None:
    """The third acceptance criterion: no wall clock, no randomness, the same route twice."""
    first = route(START, FINISH, FLAT, HeldField(CALM), starts_at=START_AT)
    second = route(START, FINISH, FLAT, HeldField(CALM), starts_at=START_AT)
    assert first == second
    assert [point.arrived_at for point in first.points] == [
        point.arrived_at for point in second.points
    ]


def test_every_point_carries_the_reading_that_produced_it() -> None:
    """A route that cannot say why it bent is a line, not a plan."""
    result = route(START, FINISH, FLAT, HeldField(CALM), starts_at=START_AT)
    for point in result.points:
        assert point.index >= 1
        assert point.ground_speed_knots > 0
        assert 0 <= point.heading_deg < 360
        assert 0 <= point.twa_deg <= 180
        assert point.tws_knots == 10.0
    # A beam reach in a northerly is 90° TWA, and the polar in force is the flat six knots.
    assert result.points[1].boat_speed_knots == pytest.approx(6.0)
    # The last leg is the bearing recomputed from the point before it, so it is the same heading
    # within the trunkation of the coordinates, not to the hundredth of a degree.
    assert abs(result.points[-1].heading_deg - result.points[-2].heading_deg) < 0.5


def test_a_held_field_says_it_is_one_reading() -> None:
    """The reader must be able to tell a typed vector from a forecast, from the route itself."""
    held = HeldField(CALM)
    assert held.at(50.0, -130.0, START_AT) == CALM
    assert "one reading held over the whole course" in held.describe()
    result = route(START, FINISH, FLAT, held, starts_at=START_AT)
    assert result.field == held.describe()
    assert result.warnings[0] == held.describe()


def test_a_series_field_samples_time_but_not_place() -> None:
    """The second half of the same promise: a series is one point's forecast, and says so."""
    series = conditions_series(
        [
            WindSample(at=START_AT, from_deg=0.0, knots=10.0),
            WindSample(at=START_AT + timedelta(hours=2), from_deg=0.0, knots=14.0),
        ],
        [
            CurrentSample(at=START_AT, set_deg=90.0, drift_knots=0.0),
            CurrentSample(at=START_AT + timedelta(hours=2), set_deg=90.0, drift_knots=0.0),
        ],
    )
    field = SeriesField(series)
    assert field.at(0.0, 0.0, START_AT) == series.at(START_AT)
    assert "the position is not sampled" in field.describe()

    result = route(START, FINISH, FLAT, field, starts_at=START_AT)
    assert "forecast series" in result.field
    assert result.points[0].wind_from_deg == 0.0


class FakePlaces:
    """A current by place, as answers per position, so the field's own logic is what is tested."""

    def __init__(self, answers: dict[tuple[float, float], CurrentSample]) -> None:
        self.answers = answers
        self.asked: list[tuple[float, float]] = []

    def at(self, latitude: float, longitude: float, moment: datetime) -> CurrentSample | None:
        self.asked.append((latitude, longitude))
        return self.answers.get((round(latitude, 3), round(longitude, 3)))

    def describe(self) -> str:
        return "current: the CO-OPS prediction stations within 20 nm of each point"


def _place_series() -> ConditionsAt:
    """A steadier series than the calm one, so a replaced current is visible in the reading."""
    return conditions_series(
        [
            WindSample(at=START_AT, from_deg=0.0, knots=10.0),
            WindSample(at=START_AT + timedelta(hours=2), from_deg=0.0, knots=10.0),
        ],
        [
            CurrentSample(at=START_AT, set_deg=90.0, drift_knots=0.5),
            CurrentSample(at=START_AT + timedelta(hours=2), set_deg=90.0, drift_knots=0.5),
        ],
    )


def test_a_place_field_reads_the_current_of_the_pass_it_is_in() -> None:
    """SCRUM-958: Deception Pass and Wasp Passage are two stations, so two vectors."""
    places = FakePlaces(
        {(START[1], START[2]): CurrentSample(at=START_AT, set_deg=270.0, drift_knots=2.0)}
    )
    field = PlaceField(_place_series(), places)

    at_start = field.at(START[1], START[2], START_AT)
    assert (at_start.current_set_deg, at_start.current_drift_knots) == (270.0, 2.0)
    assert at_start.wind_knots == 10.0
    assert "the CO-OPS prediction stations within 20 nm" in field.describe()
    assert "no station was within range" not in field.describe()


def test_a_point_no_station_reaches_holds_the_series_and_says_so() -> None:
    """The fallback is named, not silent: a held vector must not look like a sampled one."""
    field = PlaceField(_place_series(), FakePlaces({}))
    assert field.at(48.0, -122.0, START_AT).current_drift_knots == 0.5
    assert "no station was within range at 1 point(s)" in field.describe()

    result = route(START, FINISH, FLAT, field, starts_at=START_AT)
    assert "no station was within range" in result.field


def test_a_route_carries_the_place_fields_sentence() -> None:
    """What a reader is told about the field is the field's own sentence, in the warnings."""
    places = FakePlaces(
        {(START[1], START[2]): CurrentSample(at=START_AT, set_deg=270.0, drift_knots=2.0)}
    )
    field = PlaceField(_place_series(), places)
    result = route(START, FINISH, FLAT, field, starts_at=START_AT)

    assert result.field == field.describe()
    assert result.warnings[0] == field.describe()
    assert places.asked  # the search read the water it was in, not one vector for the leg


def test_a_conditions_note_travels_with_the_route() -> None:
    """A fetched conditions note is carried on the route's warnings."""
    result = route(
        START,
        FINISH,
        FLAT,
        HeldField(CALM),
        starts_at=START_AT,
        conditions_note="conditions: recorded forecast, retrieved 2026-11-07T12:00Z.",
    )
    assert not any("not verified by the crew" in warning for warning in result.warnings)
    assert result.warnings[-1].startswith("conditions: recorded forecast")
    # The grid is part of the answer, not a footnote: a coarser cell is a different route.
    assert any("NM grid at" in warning for warning in result.warnings)


def test_headings_inside_the_polar_edge_are_refused_and_counted() -> None:
    """A heading below or above the table's TWA edge cannot be held and is refused (SCRUM-1479)."""
    # Wind from the north and a heading north is 0° TWA: inside the cone, outside this polar's
    # 45° upwind edge. The beam reach to the east is inside the table; the search refuses the
    # headings it cannot hold and says how many.
    result = route(
        START,
        FINISH,
        FLAT,
        HeldField(CALM),
        starts_at=START_AT,
        max_turn_deg=90.0,
        heading_step_deg=15.0,
    )
    assert any("inside the polar's 45–180° edge and were refused" in w for w in result.warnings)
    assert all(point.twa_deg >= FLAT.twa[0] - 1e-9 for point in result.points[1:])


def test_readings_outside_the_wind_speed_range_keep_the_edge_speed_and_are_counted() -> None:
    """A wind speed off the table keeps the edge speed and is counted, not hidden."""
    strong = Conditions(
        wind_from_deg=0.0, wind_knots=30.0, current_set_deg=90.0, current_drift_knots=0.0
    )
    result = route(START, FINISH, FLAT, HeldField(strong), starts_at=START_AT)
    assert any("outside the polar's grid" in warning for warning in result.warnings)
    assert candidates_sentence(result.warnings) > 0


def test_a_heading_that_cannot_make_ground_is_refused_and_counted() -> None:
    """A heading that goes nowhere is dropped and counted rather than given a zero speed."""
    # Dead downwind this table gives no boatspeed at all, so heading south, with no current to
    # carry it, is a candidate that cannot move. The route to the east still exists.
    dead_run = PolarTable.from_points(
        (twa, tws, 0.0 if twa == 180.0 else 6.0)
        for twa in (45.0, 90.0, 135.0, 180.0)
        for tws in (5.0, 10.0, 20.0)
    )
    result = route(START, FINISH, dead_run, HeldField(CALM), starts_at=START_AT)
    assert result.refused >= 1
    assert any("could not be made good" in warning for warning in result.warnings)
    assert result.points[-1].longitude == pytest.approx(FINISH[2])


def test_a_course_that_cannot_be_linked_at_all_is_refused_by_name() -> None:
    """No candidate survives, so no route exists: say that rather than return a line."""
    foul = Conditions(
        wind_from_deg=0.0, wind_knots=10.0, current_set_deg=270.0, current_drift_knots=6.0
    )
    with pytest.raises(ValueError, match="did not reach"):
        route(
            START,
            FINISH,
            FLAT,
            HeldField(foul),
            starts_at=START_AT,
            max_turn_deg=0.0,
            max_steps=5,
        )


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"starts_at": datetime(2026, 11, 7, 16, 0)}, "must carry a timezone"),
        ({"step_seconds": 0.0}, "between 0 and 3600"),
        ({"step_seconds": 7200.0}, "between 0 and 3600"),
        ({"heading_step_deg": 0.0}, "at most 90"),
        ({"heading_step_deg": 120.0}, "at most 90"),
        ({"max_turn_deg": 200.0}, "between 0 and 180"),
        ({"cell_nm": 0.0}, "positive number of nautical miles"),
        ({"max_steps": 0}, "at least 1"),
        ({"max_steps": 10000, "step_seconds": 3600.0}, "48 h"),
        ({"max_evaluations": 0}, "at least 1"),
    ],
)
def test_search_settings_that_cannot_be_used_are_refused(
    changes: dict[str, object], message: str
) -> None:
    """Every limit is checked before a candidate is evaluated, with the number named."""
    settings: dict[str, object] = {"starts_at": START_AT, **changes}
    with pytest.raises(ValueError, match=message):
        route(START, FINISH, FLAT, HeldField(CALM), **settings)  # type: ignore[arg-type]


def test_positions_beyond_the_planar_step_or_identical_are_refused() -> None:
    """Latitude is scaled by its cosine; at the pole that factor is zero, so it is refused."""
    with pytest.raises(ValueError, match="not computed beyond"):
        route(("Start", 85.0, -122.0), FINISH, FLAT, HeldField(CALM), starts_at=START_AT)
    with pytest.raises(ValueError, match="outside -180–180"):
        route(("Start", 48.0, 200.0), FINISH, FLAT, HeldField(CALM), starts_at=START_AT)
    with pytest.raises(ValueError, match="are the same position"):
        route(START, ("Finish", 48.0, -122.0), FLAT, HeldField(CALM), starts_at=START_AT)


def test_the_step_horizon_and_evaluation_caps_are_refused_with_their_limit() -> None:
    """Each bound names itself: no ticket to guess at, and no silent give-up either."""
    with pytest.raises(ValueError, match="the horizon is 1 steps"):
        route(START, FINISH, FLAT, HeldField(CALM), starts_at=START_AT, max_steps=1)
    with pytest.raises(ValueError, match="the candidate cap is the job budget"):
        route(START, FINISH, FLAT, HeldField(CALM), starts_at=START_AT, max_evaluations=5)


def test_a_pruned_frontier_returns_the_same_route_as_an_unpruned_one() -> None:
    """The cell is a coarse grid, not a different answer: on a small fixture the routes agree."""
    # A cell fine enough that no two candidates share one keeps every position, so nothing is
    # dominated: the pruned search must arrive at the same point at the same moment.
    finish = ("Finish", 48.0, -122.0 + 0.4 / (60.0 * math.cos(math.radians(48.0))))
    pruned = route(START, finish, FLAT, HeldField(CALM), starts_at=START_AT)
    unpruned = route(START, finish, FLAT, HeldField(CALM), starts_at=START_AT, cell_nm=1e-6)
    assert unpruned.arrived_at == pruned.arrived_at
    assert unpruned.distance_nm == pruned.distance_nm
    assert unpruned.points == pruned.points
    assert any("dominated" in warning for warning in pruned.warnings)


def test_a_twenty_mile_leg_solves_inside_the_runtime_budget() -> None:
    """The acceptance budget: 20 NM inside the documented seconds, on this grid, measured."""
    finish = ("Finish", 48.0, -122.0 + 20.0 / (60.0 * math.cos(math.radians(48.0))))
    started = time.perf_counter()
    result = route(START, finish, FLAT, HeldField(CALM), starts_at=START_AT)
    elapsed = time.perf_counter() - started
    assert elapsed < 30.0, f"a 20 NM leg took {elapsed:.1f} s, past the documented 30 s"
    # One node per cell is the memory bound the pruned frontier carries, so the candidates the
    # expansion evaluated are the thing a long leg multiplies.
    assert result.candidates < 2_000_000
    assert result.points[-1].longitude == pytest.approx(finish[2])


def test_a_single_heading_search_still_reaches_a_mark_dead_ahead() -> None:
    """`max_turn_deg=0` is a legitimate setting: one heading per step, the bearing to the finish."""
    result: Route = route(
        START, FINISH, FLAT, HeldField(CALM), starts_at=START_AT, max_turn_deg=0.0
    )
    assert result.points[-1].longitude == pytest.approx(FINISH[2])
    assert result.steps >= 1


def test_a_sail_factor_scales_the_boatspeed() -> None:
    """The sail reaches the router as a factor, so the line changes with the sail."""
    plain = route(START, FINISH, FLAT, HeldField(CALM), starts_at=START_AT)
    fast = route(START, FINISH, FLAT, HeldField(CALM), starts_at=START_AT, sail_factor=2.0)

    assert fast.arrived_at < plain.arrived_at
    assert fast.duration_seconds < plain.duration_seconds


def test_a_course_is_solved_leg_by_leg_with_an_arrival_at_each_mark() -> None:
    """The acceptance path: a leg per mark pair, a sail per leg, and arrivals that only advance."""
    result = route_course(
        [START, MIDDLE, FINISH], FLAT, HeldField(CALM), DEFAULT_RULES, starts_at=START_AT
    )

    assert [leg.index for leg in result.legs] == [1, 2]
    assert [(leg.from_waypoint, leg.to_waypoint) for leg in result.legs] == [
        ("M01", "M02"),
        ("M02", "M03"),
    ]
    assert all(leg.sail for leg in result.legs)
    # The second leg starts inside the water the first one arrives in, not at the gun.
    assert result.legs[1].started_at == result.legs[0].arrived_at
    assert result.legs[0].arrived_at < result.legs[1].arrived_at
    assert result.arrived_at == result.legs[1].arrived_at
    assert result.distance_nm == pytest.approx(sum(leg.distance_nm for leg in result.legs))
    # Both legs are the same beam reach, so the sail in force earns both and nothing changes.
    assert result.legs[0].sail == result.legs[1].sail
    assert result.steps == sum(leg.steps for leg in result.legs)
    assert result.candidates == sum(leg.candidates for leg in result.legs)


def test_the_routed_plan_is_the_plan_the_exports_render() -> None:
    """The routed schedule is the evaluator's plan shape, with each leg's line in its points."""
    plan = route_plan(
        [START, MIDDLE, FINISH], FLAT, HeldField(CALM), DEFAULT_RULES, starts_at=START_AT
    )

    assert [leg.index for leg in plan.legs] == [1, 2]
    assert all(leg.points for leg in plan.legs), "a routed leg carries the line it was found on"
    # Each leg ends on its mark, so the track is dense and puts the mark where the map does.
    assert plan.legs[0].points[-1].latitude == pytest.approx(MIDDLE[1], abs=1e-6)
    assert plan.legs[0].points[-1].longitude == pytest.approx(MIDDLE[2], abs=1e-6)
    assert plan.arrived_at == plan.legs[-1].arrived_at


def test_a_routed_plan_keeps_the_heading_and_twa_of_every_point() -> None:
    """Each point keeps the reading that steered it, so a tack or gybe can be found from it."""
    plan = route_plan([START, FINISH], FLAT, HeldField(CALM), DEFAULT_RULES, starts_at=START_AT)
    leg = plan.legs[0]

    assert leg.points
    assert all(point.heading_deg is not None for point in leg.points)
    assert all(point.twa_deg is not None for point in leg.points)
    assert leg.points[0].heading_deg == pytest.approx(90.0, abs=0.1)
    assert leg.points[0].twa_deg == pytest.approx(90.0, abs=0.1)
    # A straight beam reach crosses no wind axis, so it makes no mark.
    assert leg.manoeuvres == ()


def test_a_favourable_band_changes_the_path_of_the_leg_between_marks() -> None:
    """Acceptance: a favourable against adverse current changes the line between the marks."""
    favour = route_course(
        [START, FINISH],
        FLAT,
        Patch(set_deg=90.0, drift=2.0, west_nm=0.6, east_nm=1.4, south_nm=0.1, north_nm=0.5),
        DEFAULT_RULES,
        starts_at=START_AT,
    )
    against = route_course(
        [START, FINISH],
        FLAT,
        Patch(set_deg=270.0, drift=2.0, west_nm=0.6, east_nm=1.4, south_nm=-0.2, north_nm=0.2),
        DEFAULT_RULES,
        starts_at=START_AT,
    )

    assert favour.duration_seconds < against.duration_seconds
    assert favour.legs[0].points != against.legs[0].points


def test_a_headland_across_the_line_is_crossed_only_when_no_grid_is_given() -> None:
    """Acceptance: the leg goes round land the grid names, and says so when no grid was given."""
    headland = Headland()
    direct = route(START, FINISH, FLAT, HeldField(CALM), starts_at=START_AT)
    assert any(headland.is_land(point.latitude, point.longitude) for point in direct.points)
    assert any("land was not checked" in warning for warning in direct.warnings)

    around = route(START, FINISH, FLAT, HeldField(CALM), starts_at=START_AT, land=headland)

    assert not any(headland.is_land(point.latitude, point.longitude) for point in around.points)
    assert around.points[-1].longitude == pytest.approx(FINISH[2])
    assert around.distance_nm > direct.distance_nm
    warning = next(item for item in around.warnings if "dropped" in item)
    assert headland.source in warning
    assert "the first at" in warning
    # The start and the finish are marks, not steps: a race may put either on the shoreline.
    assert not any("land was not checked" in item for item in around.warnings)


def test_a_routed_course_hands_the_same_grid_to_every_leg() -> None:
    """The schedule's legs are solved against the grid the course was given, not a fresh one."""
    headland = Headland()
    result = route_course(
        [START, FINISH],
        FLAT,
        HeldField(CALM),
        DEFAULT_RULES,
        starts_at=START_AT,
        land=headland,
    )

    points = result.legs[0].points
    assert not any(headland.is_land(point.latitude, point.longitude) for point in points)
    assert any("dropped" in warning for warning in result.legs[0].warnings)


def test_a_finish_beside_an_islet_is_approached_round_it() -> None:
    """The last straight line is sampled too: the mark is reachable, the water before it is not."""
    islet = Headland(west_nm=1.85, east_nm=1.93, south_nm=-0.05, north_nm=0.05)
    result = route(START, FINISH, FLAT, HeldField(CALM), starts_at=START_AT, land=islet)

    assert not any(islet.is_land(point.latitude, point.longitude) for point in result.points)
    assert result.points[-1].longitude == pytest.approx(FINISH[2])


def test_a_search_with_no_water_left_names_the_grid_that_blocked_it() -> None:
    """A grid that calls the whole leg land refuses by name, not as a horizon that gave up."""
    wall = Headland(west_nm=-10.0, east_nm=10.0, south_nm=-10.0, north_nm=10.0)
    with pytest.raises(ValueError, match="ran into land on the GLOBE v1.0 test rectangle"):
        route(START, FINISH, FLAT, HeldField(CALM), starts_at=START_AT, land=wall)


def test_a_course_needs_two_marks_and_a_crossover_table() -> None:
    """A leg needs two ends and a sail, and each refusal is one sentence naming what is missing."""
    with pytest.raises(ValueError, match="at least two marks"):
        route_course([START], FLAT, HeldField(CALM), DEFAULT_RULES, starts_at=START_AT)
    with pytest.raises(ValueError, match="crossover table is empty"):
        route_course([START, FINISH], FLAT, HeldField(CALM), (), starts_at=START_AT)
    with pytest.raises(ValueError, match="sail factor"):
        route(START, FINISH, FLAT, HeldField(CALM), starts_at=START_AT, sail_factor=0.0)
    with pytest.raises(ValueError, match="change margin"):
        route_course(
            [START, FINISH],
            FLAT,
            HeldField(CALM),
            DEFAULT_RULES,
            starts_at=START_AT,
            change_margin=1.0,
        )


@dataclass(frozen=True)
class Shoal:
    """A rectangle of invented shallow water, and the boat's draft applied to it (SCRUM-845).

    The grid is the test's own rather than the recorded bay, for the reason `Headland` gives: the
    router reads the depths it is handed, so a detour can only be explained by the shoal.
    """

    depth_m: float = 5.0
    draft_m: float = 2.13
    west_nm: float = 0.8
    east_nm: float = 1.2
    south_nm: float = -0.3
    north_nm: float = 0.3
    coverage: bool = True
    no_answer: bool = False
    source: str = "NOAA ENC test rectangle (invented depth, not chart data)"

    @property
    def required_m(self) -> float:
        """Three drafts, the rule the router applies."""
        return self.draft_m * 3.0

    def covers(self, latitude: float, longitude: float) -> bool:
        """Coverage is the whole fixture unless a test asks for a grid that ends early."""
        return self.coverage

    def shallow(self, latitude: float, longitude: float) -> float | None:
        """The shoal's depth inside the rectangle, deep water outside it, or no answer."""
        northing, easting = _offsets(latitude, longitude)
        inside = (
            self.west_nm <= easting <= self.east_nm and self.south_nm <= northing <= self.north_nm
        )
        if not inside:
            return 10.0
        return None if self.no_answer else self.depth_m

    def too_shallow(self, latitude: float, longitude: float) -> bool:
        """Whether a point is water this boat may not enter, the way the router decides it."""
        found = self.shallow(latitude, longitude)
        return found is None or found < self.required_m


def test_a_shoal_across_the_line_is_routed_around_for_a_deep_draft() -> None:
    """Acceptance: the depth term moves the line, and a shallower draft may go straight through."""
    shoal = Shoal()

    # Without a depth grid the direct line crosses the shoal: this is the failure the term prevents.
    without = route(START, FINISH, FLAT, HeldField(CALM), starts_at=START_AT)
    assert any(shoal.too_shallow(point.latitude, point.longitude) for point in without.points)
    assert any("water depth was not checked" in item for item in without.warnings)

    around = route(START, FINISH, FLAT, HeldField(CALM), starts_at=START_AT, depth=shoal)

    assert not any(shoal.too_shallow(point.latitude, point.longitude) for point in around.points)
    assert around.points[-1].longitude == pytest.approx(FINISH[2])
    assert around.distance_nm > without.distance_nm
    warning = next(item for item in around.warnings if "shallower than this boat needs" in item)
    assert shoal.source in warning
    assert "records 5 m" in warning
    assert "a draft of 2.13 m needs 6.39 m" in warning

    # The same water, a boat that floats on it: 1.5 m needs 4.5 m, and the line is the direct one.
    shallow_draft = Shoal(draft_m=1.5)
    through = route(START, FINISH, FLAT, HeldField(CALM), starts_at=START_AT, depth=shallow_draft)
    assert any(shoal.too_shallow(point.latitude, point.longitude) for point in through.points)
    assert not any("shallower than this boat needs" in item for item in through.warnings)
    assert through.distance_nm == pytest.approx(without.distance_nm)


def test_a_routed_course_hands_the_same_depth_to_every_leg() -> None:
    """The schedule's legs are tested against the grid the course was given, not a fresh one."""
    shoal = Shoal()
    result = route_course(
        [START, FINISH],
        FLAT,
        HeldField(CALM),
        DEFAULT_RULES,
        starts_at=START_AT,
        depth=shoal,
    )

    points = result.legs[0].points
    assert not any(shoal.too_shallow(point.latitude, point.longitude) for point in points)
    assert any("shallower than this boat needs" in item for item in result.legs[0].warnings)


def test_a_cell_with_no_recorded_depth_is_refused_rather_than_read_as_clear() -> None:
    """Failing closed: the recording's silence is not an answer that the water is deep."""
    silent = Shoal(no_answer=True)
    around = route(START, FINISH, FLAT, HeldField(CALM), starts_at=START_AT, depth=silent)

    assert not any(silent.too_shallow(point.latitude, point.longitude) for point in around.points)
    warning = next(item for item in around.warnings if "records no depth area" in item)
    assert silent.source in warning
    assert "is not clear water" in warning

    wall = Shoal(no_answer=True, west_nm=-10.0, east_nm=10.0, south_nm=-10.0, north_nm=10.0)
    with pytest.raises(ValueError, match="were in water too shallow for the boat's draft"):
        route(START, FINISH, FLAT, HeldField(CALM), starts_at=START_AT, depth=wall)


def test_a_grid_that_does_not_cover_the_leg_says_what_it_could_not_check() -> None:
    """Outside the recording the route still plans, and says how many samples were unchecked."""
    outside = Shoal(coverage=False)
    result = route(START, FINISH, FLAT, HeldField(CALM), starts_at=START_AT, depth=outside)

    warning = next(item for item in result.warnings if "outside the" in item)
    assert outside.source in warning
    assert "sampled points" in warning
    assert not any("shallower than this boat needs" in item for item in result.warnings)


def test_a_finish_beside_a_shoal_is_approached_round_it() -> None:
    """The last straight line is sampled: the mark is reachable, the water before it is not."""
    shoal = Shoal(depth_m=1.0, west_nm=1.85, east_nm=1.93, south_nm=-0.05, north_nm=0.05)
    result = route(START, FINISH, FLAT, HeldField(CALM), starts_at=START_AT, depth=shoal)

    assert not any(shoal.too_shallow(point.latitude, point.longitude) for point in result.points)
    assert result.points[-1].longitude == pytest.approx(FINISH[2])
    assert any("shallower than this boat needs" in item for item in result.warnings)

    # The same line, a cell with no answer: the finish is still refused at the last hop, and the
    # route says the recording is silent there rather than that the water is deep (SCRUM-845).
    silent = Shoal(no_answer=True, west_nm=1.85, east_nm=1.93, south_nm=-0.05, north_nm=0.05)
    around = route(START, FINISH, FLAT, HeldField(CALM), starts_at=START_AT, depth=silent)
    assert not any(silent.too_shallow(point.latitude, point.longitude) for point in around.points)
    assert any("records no depth area" in item for item in around.warnings)


def test_a_search_with_no_water_left_names_the_depth_that_blocked_it() -> None:
    """A shoal over the whole leg refuses by name, not as a horizon that gave up."""
    wall = Shoal(depth_m=1.0, west_nm=-10.0, east_nm=10.0, south_nm=-10.0, north_nm=10.0)
    with pytest.raises(ValueError, match="were in water too shallow for the boat's draft"):
        route(START, FINISH, FLAT, HeldField(CALM), starts_at=START_AT, depth=wall)


def test_fetched_conditions_are_named_on_the_course() -> None:
    """The course, not each leg, carries the conditions note."""
    result = route_course(
        [START, FINISH],
        FLAT,
        HeldField(CALM),
        DEFAULT_RULES,
        starts_at=START_AT,
        conditions_note="conditions: fetched from Open-Meteo HRRR",
    )

    assert not any("the course is official" in warning for warning in result.warnings)
    assert "conditions: fetched from Open-Meteo HRRR" in result.warnings


# --- rounding sides (SCRUM-759) --------------------------------------------------------------

# A course that bends at its middle mark: two miles east, then a mile north. The bend is what gives
# the mark a side to be passed on, and it is the geometry a windward mark leaves.
NORTH = ("North", 48.02, -121.975)
BENT = [START, MIDDLE, NORTH]


def _gate_offsets(index: int, sides: list[str | None]) -> tuple[float, float]:
    """The point the route rounded `BENT[index]` at, in northing and easting from the start."""
    result = route_course(
        BENT, FLAT, HeldField(CALM), DEFAULT_RULES, starts_at=START_AT, rounding=sides
    )
    rounding = next(item for item in result.roundings if item.name == BENT[index][0])
    return _offsets(rounding.latitude, rounding.longitude)


def test_a_mark_left_to_port_is_rounded_on_its_port_side() -> None:
    """The line passes the mark rather than through it, with the mark on the boat's left."""
    result = route_course(
        BENT,
        FLAT,
        HeldField(CALM),
        DEFAULT_RULES,
        starts_at=START_AT,
        rounding=[None, "port", None],
    )

    assert [(rounding.name, rounding.side) for rounding in result.roundings] == [("Middle", "port")]
    # Half the gap south and half east of the mark: square to the north-east the boat travels, and
    # on the right of it, which leaves the mark to port.
    half = ROUNDING_GAP_NM / math.sqrt(2.0)
    mark_north, mark_east = _offsets(MIDDLE[1], MIDDLE[2])
    northing, easting = _offsets(result.roundings[0].latitude, result.roundings[0].longitude)
    assert northing == pytest.approx(mark_north - half, abs=1e-6)
    assert easting == pytest.approx(mark_east + half, abs=1e-6)
    # Both legs meeting there end at that point: the trace passes it, it does not cross it.
    assert result.legs[0].points[-1].latitude == pytest.approx(result.roundings[0].latitude)
    assert result.legs[1].points[0].latitude == pytest.approx(result.roundings[0].latitude)
    assert result.legs[0].points[-1].latitude != pytest.approx(MIDDLE[1], abs=1e-6)


def test_a_mark_left_to_starboard_passes_it_the_other_way() -> None:
    """The same course with the other side: the line is bent to the other side of the mark."""
    half = ROUNDING_GAP_NM / math.sqrt(2.0)
    mark_north, mark_east = _offsets(MIDDLE[1], MIDDLE[2])
    northing, easting = _gate_offsets(1, [None, "starboard", None])

    assert northing == pytest.approx(mark_north + half, abs=1e-6)
    assert easting == pytest.approx(mark_east - half, abs=1e-6)


def test_the_route_check_agrees_with_the_rounded_route() -> None:
    """Acceptance: the route and the check agree about every constrained mark's side."""
    # The second leg is a reach at 53° TWA rather than a dead beat: a mark rounded just before an
    # upwind leg has to be weathered on a board the router finds (SCRUM-1479).
    bend = [START, MIDDLE, ("North-east", 48.02, -121.935)]
    for side in ("port", "starboard"):
        result = route_course(
            bend,
            FLAT,
            HeldField(CALM),
            DEFAULT_RULES,
            starts_at=START_AT,
            rounding=[None, side, None],
        )
        positions = [
            (point.latitude, point.longitude) for leg in result.legs for point in leg.points
        ]
        marks = tuple(
            RoundMark(name=name, position=(latitude, longitude), rounding=given)
            for (name, latitude, longitude), given in zip(bend, [None, side, None], strict=True)
        )
        validation = check(positions, obstacles=None, marks=marks)

        codes = [finding.code for finding in validation.findings]
        assert "rounding_side_mismatch" not in codes, side
        assert "mark_not_rounded" not in codes, side


def test_a_course_with_no_stated_side_plans_as_it_did() -> None:
    """No side given is no constraint: the legs still end on their marks and nothing is claimed."""
    result = route_course(BENT, FLAT, HeldField(CALM), DEFAULT_RULES, starts_at=START_AT)

    assert result.roundings == ()
    assert result.legs[0].points[-1].latitude == pytest.approx(MIDDLE[1], abs=1e-6)
    assert not any("rounding" in warning for warning in result.plan.warnings)


def test_a_course_with_one_stated_side_names_only_that_mark() -> None:
    """A mark with no side says nothing; the one the route rounds is the one named (SCRUM-1033)."""
    plan = route_plan(
        BENT,
        FLAT,
        HeldField(CALM),
        DEFAULT_RULES,
        starts_at=START_AT,
        rounding=[None, "port", None],
    )

    assert not any("no rounding side is recorded" in item for item in plan.warnings)
    assert any("M02 must be left to port" in item for item in plan.warnings)


def test_a_side_on_the_first_or_last_mark_is_reported_rather_than_sailed() -> None:
    """A route begins and ends on those marks, so a side there is the check's finding, not ours."""
    result = route_course(
        BENT,
        FLAT,
        HeldField(CALM),
        DEFAULT_RULES,
        starts_at=START_AT,
        rounding=["port", None, "starboard"],
    )

    assert result.roundings == ()
    assert result.legs[0].points[-1].latitude == pytest.approx(MIDDLE[1], abs=1e-6)
    assert any("'M01' is not sailed" in item for item in result.warnings)
    assert any("'M03' is not sailed" in item for item in result.warnings)


def test_the_same_sides_give_the_same_route() -> None:
    """Determinism is unchanged by the constraint: one answer, twice, point for point."""
    sides = [None, "starboard", None]
    first = route_course(
        BENT, FLAT, HeldField(CALM), DEFAULT_RULES, starts_at=START_AT, rounding=sides
    )
    second = route_course(
        BENT, FLAT, HeldField(CALM), DEFAULT_RULES, starts_at=START_AT, rounding=sides
    )

    assert [leg.points for leg in first.legs] == [leg.points for leg in second.legs]
    assert first.arrived_at == second.arrived_at


def test_a_course_dead_straight_through_a_mark_passes_it_on_the_stated_side() -> None:
    """A gate the SI says to pass on one side has no bend to follow, so the line is offset."""
    result = route_course(
        [START, MIDDLE, FINISH],
        FLAT,
        HeldField(CALM),
        DEFAULT_RULES,
        starts_at=START_AT,
        rounding=[None, "port", None],
    )

    mark_north, mark_east = _offsets(MIDDLE[1], MIDDLE[2])
    northing, easting = _offsets(result.roundings[0].latitude, result.roundings[0].longitude)
    # Due east, so the right of the boat is south: the mark is left to port by passing south of it.
    assert northing == pytest.approx(mark_north - ROUNDING_GAP_NM, abs=1e-6)
    assert easting == pytest.approx(mark_east, abs=1e-6)


def test_a_mark_repeated_on_the_course_still_gives_its_side_a_direction() -> None:
    """Two marks at one position have no heading between them; the side comes from the next leg."""
    result = route_course(
        [START, START, FINISH],
        FLAT,
        HeldField(CALM),
        DEFAULT_RULES,
        starts_at=START_AT,
        rounding=[None, "port", None],
    )

    assert [(rounding.name, rounding.side) for rounding in result.roundings] == [("Start", "port")]
    assert result.legs[-1].points[-1].longitude == pytest.approx(FINISH[2])


def test_a_course_that_reverses_at_a_mark_uses_the_leg_it_arrived_on() -> None:
    """A 180° turn has no bisector, so the direction the boat arrives on is the one that counts."""
    back = ("Back", 48.0, -122.05)
    result = route_course(
        [START, MIDDLE, back],
        FLAT,
        HeldField(CALM),
        DEFAULT_RULES,
        starts_at=START_AT,
        rounding=[None, "starboard", None],
    )

    mark_north, _ = _offsets(MIDDLE[1], MIDDLE[2])
    northing, _ = _offsets(result.roundings[0].latitude, result.roundings[0].longitude)
    # Arriving due east, the boat passes north of the mark, which leaves the mark to starboard.
    assert northing == pytest.approx(mark_north + ROUNDING_GAP_NM, abs=1e-6)


def test_a_rounding_list_belongs_to_one_mark_each() -> None:
    """A side that names no mark is refused by name rather than applied to the wrong one."""
    with pytest.raises(ValueError, match="rounding has 2 entries for 3 marks"):
        route_course(
            BENT,
            FLAT,
            HeldField(CALM),
            DEFAULT_RULES,
            starts_at=START_AT,
            rounding=["port", None],
        )


# --- the wind by place, and the sail by heading (SCRUM-1082) -------------------------------------

# A wind that turns from north at the start to east at the finish, read at the two marks: the head
# of the leg is a reach and its tail is a beat. No station reaches this fixture, so the current is
# the gun's, held where a station would have answered.
TURNING = ProbeField(
    probes=(
        WindProbe(
            latitude=START[1],
            longitude=START[2],
            samples=(WindSample(at=START_AT, from_deg=0.0, knots=10.0),),
        ),
        WindProbe(
            latitude=FINISH[1],
            longitude=FINISH[2],
            samples=(WindSample(at=START_AT, from_deg=90.0, knots=10.0),),
        ),
    ),
    places=FakePlaces({}),
    held=CALM,
)

# A reach pays on the kite and a beat pays on the jib, and neither band covers the other's angle:
# when the wind turns far enough, the sail in force stops covering the course and the jib replaces
# it at the table's own edge, without waiting for a faster sail to earn the change.
REACH_AND_BEAT = (
    SailRule("Jib", 0.0, 59.0, 0.0, 30.0, 0.6),
    SailRule("Kite", 59.0, 180.0, 0.0, 30.0, 1.3),
)

# A reach at the start turning to a beat at the finish, both inside the flat polar's 45–180° edge.
TURNING_BEAT = ProbeField(
    probes=(
        WindProbe(
            latitude=START[1],
            longitude=START[2],
            samples=(WindSample(at=START_AT, from_deg=0.0, knots=10.0),),
        ),
        WindProbe(
            latitude=FINISH[1],
            longitude=FINISH[2],
            samples=(WindSample(at=START_AT, from_deg=45.0, knots=10.0),),
        ),
    ),
    places=FakePlaces({}),
    held=CALM,
)


def test_a_step_reads_the_wind_of_the_place_it_is_in() -> None:
    """Acceptance: the readings change along the line because the line moves through them."""
    result = route(START, FINISH, FLAT, TURNING, starts_at=START_AT)

    # At the start the far probe still has a little weight, so the reading is nearly northerly
    # rather than exactly the start's.
    assert result.points[0].wind_from_deg == pytest.approx(0.0, abs=5.0)
    assert result.points[-1].wind_from_deg == pytest.approx(90.0, abs=20.0)
    assert "wind read at 2 probes" in result.field


def test_the_sail_is_chosen_at_each_step_inside_a_leg() -> None:
    """A leg that turns from a reach to a beat flies the kite at its head and the jib at its tail.

    The search is held to the bearing so the wind, not the heading, is what changes: the same leg
    with the wind held would fly one sail from end to end.
    """
    result = route(
        START,
        FINISH,
        FLAT,
        TURNING_BEAT,
        starts_at=START_AT,
        max_turn_deg=0.0,
        rules=REACH_AND_BEAT,
    )

    assert result.sails == ("Kite", "Jib")
    # The sail scales the speed the polar gives, so the kite makes ground faster than the flat six
    # knots and the jib in the beat at the end makes less.
    assert result.points[1].ground_speed_knots > 6.0
    assert result.points[-1].ground_speed_knots < 6.0
    assert any(
        "at each step" in warning and "flew Kite, Jib rather than one sail throughout" in warning
        for warning in result.warnings
    )


def test_the_sail_in_force_is_the_one_the_change_penalty_is_measured_against() -> None:
    """A leg that starts on the jib keeps it until the kite earns more than the margin."""
    result = route(
        START,
        FINISH,
        FLAT,
        TURNING_BEAT,
        starts_at=START_AT,
        max_turn_deg=0.0,
        rules=REACH_AND_BEAT,
        in_force=REACH_AND_BEAT[0],
    )

    assert result.sails[0] == "Jib"
    assert "Kite" in result.sails


def test_a_leg_that_keeps_one_sail_says_nothing_about_a_change() -> None:
    """One sail over the whole leg is what the wind gave, and the route does not report a change."""
    result = route(START, FINISH, FLAT, HeldField(CALM), starts_at=START_AT, rules=REACH_AND_BEAT)

    assert len(result.sails) == 1
    assert not any("rather than one sail" in warning for warning in result.warnings)


def test_a_routed_leg_names_the_sails_the_search_flew() -> None:
    """The leg and the plan carry the sails, not one name held over a leg that changed."""
    result = route_course([START, FINISH], FLAT, TURNING, REACH_AND_BEAT, starts_at=START_AT)

    warning = next(item for item in result.legs[0].warnings if "re-chose it at each step" in item)
    assert "Main + " in warning
    assert result.plan.legs[0].sail == result.legs[0].sail


def test_a_table_or_a_margin_that_cannot_choose_is_refused() -> None:
    """A search with no sail to choose, or a penalty that is not a fraction, is refused by name."""
    with pytest.raises(ValueError, match="crossover table is empty"):
        route(START, FINISH, FLAT, HeldField(CALM), starts_at=START_AT, rules=())
    with pytest.raises(ValueError, match="change margin"):
        route(
            START,
            FINISH,
            FLAT,
            HeldField(CALM),
            starts_at=START_AT,
            rules=DEFAULT_RULES,
            change_margin=1.0,
        )


# A boat that is fast at 45° TWA and slow on the wind's axis, so an upwind leg must tack and a
# downwind leg must gybe (SCRUM-1207). The speeds are invented for the test, not a measurement.
TACKING_POLAR = PolarTable.from_points(
    (twa, 10.0, {0: 0.5, 45: 6.0, 90: 2.0, 135: 2.0, 180: 0.5}[int(twa)])
    for twa in (0.0, 45.0, 90.0, 135.0, 180.0)
)
GYBING_POLAR = PolarTable.from_points(
    (twa, 10.0, {0: 0.5, 45: 2.0, 90: 2.0, 135: 6.0, 180: 0.5}[int(twa)])
    for twa in (0.0, 45.0, 90.0, 135.0, 180.0)
)
NORTH_WIND = HeldField(Conditions(0.0, 10.0, 90.0, 0.0))


def _penalty_warning(warnings: tuple[str, ...]) -> str | None:
    for warning in warnings:
        if "tack/gybe time" in warning:
            return warning
    return None


def test_a_turn_through_the_bow_is_a_tack_and_through_dead_downwind_is_a_gybe() -> None:
    """The router and the chart use one rule for a turn across the wind's axis (SCRUM-1207)."""
    from app.manoeuvres import turn_kind

    # Wind from the north: 315° and 45° are both 45° TWA, on opposite tacks.
    assert turn_kind(315.0, 45.0, 45.0, 45.0) == "tack"
    # 135° and 225° are both 135° TWA, on opposite gybes.
    assert turn_kind(135.0, 135.0, 225.0, 135.0) == "gybe"
    # A turn that stays on one side of the wind is neither.
    assert turn_kind(90.0, 90.0, 60.0, 60.0) is None
    assert turn_kind(45.0, 45.0, 45.0, 45.0) is None


def test_a_tack_adds_the_boats_time_to_the_arrival_and_names_it() -> None:
    """An upwind leg tacks once; the penalty is in the arrival and in a warning (SCRUM-1207)."""
    finish = ("F", 48.0 + 0.1 / 60.0, -122.0)

    def sail(penalty: float) -> Route:
        return route(
            START,
            finish,
            TACKING_POLAR,
            NORTH_WIND,
            starts_at=START_AT,
            step_seconds=40.0,
            cell_nm=0.05,
            heading_step_deg=45.0,
            max_turn_deg=90.0,
            max_steps=500,
            tack_gybe_penalty_seconds=penalty,
        )

    plain = sail(0.0)
    charged = sail(60.0)

    assert [point.heading_deg for point in charged.points] == [
        point.heading_deg for point in plain.points
    ]
    assert charged.arrived_at == plain.arrived_at + timedelta(seconds=60)
    assert charged.duration_seconds == plain.duration_seconds + 60.0
    assert _penalty_warning(plain.warnings) is None
    assert _penalty_warning(charged.warnings) == (
        "1 tack charged the tack/gybe time of 60 s each, 60 s added to the route"
    )


def test_a_gybe_adds_the_boats_time_to_the_arrival_and_names_it() -> None:
    """A downwind leg gybes once; the penalty is in the arrival and in a warning (SCRUM-1207)."""
    finish = ("F", 48.0 - 0.2 / 60.0, -122.0)

    def sail(penalty: float) -> Route:
        return route(
            START,
            finish,
            GYBING_POLAR,
            NORTH_WIND,
            starts_at=START_AT,
            step_seconds=100.0,
            cell_nm=0.05,
            heading_step_deg=45.0,
            max_turn_deg=90.0,
            max_steps=500,
            tack_gybe_penalty_seconds=penalty,
        )

    plain = sail(0.0)
    charged = sail(60.0)

    assert [point.heading_deg for point in charged.points] == [
        point.heading_deg for point in plain.points
    ]
    assert charged.arrived_at == plain.arrived_at + timedelta(seconds=60)
    assert _penalty_warning(charged.warnings) == (
        "1 gybe charged the tack/gybe time of 60 s each, 60 s added to the route"
    )


def test_a_turn_on_one_side_of_the_wind_is_not_charged() -> None:
    """Several turns on one side of the wind cost the boat nothing (SCRUM-1207)."""
    finish = ("F", 48.0 + 0.2 / 60.0, -122.0)
    charged = route(
        START,
        finish,
        TACKING_POLAR,
        NORTH_WIND,
        starts_at=START_AT,
        step_seconds=40.0,
        cell_nm=0.05,
        heading_step_deg=45.0,
        max_turn_deg=90.0,
        max_steps=500,
        tack_gybe_penalty_seconds=60.0,
    )

    # The headings move from 315° towards north on the same tack before the one tack at about 39°.
    headings = [point.heading_deg or 0.0 for point in charged.points]
    assert any(315.0 < heading < 360.0 for heading in headings)
    assert _penalty_warning(charged.warnings) == (
        "1 tack charged the tack/gybe time of 60 s each, 60 s added to the route"
    )


def test_zero_tack_gybe_penalty_matches_the_route_without_the_penalty() -> None:
    """A zero penalty leaves the route exactly as it was (SCRUM-1207)."""
    default = route(START, FINISH, FLAT, HeldField(CALM), starts_at=START_AT)
    zero = route(
        START,
        FINISH,
        FLAT,
        HeldField(CALM),
        starts_at=START_AT,
        tack_gybe_penalty_seconds=0.0,
    )
    assert zero == default
    assert _penalty_warning(default.warnings) is None


def test_a_tack_gybe_penalty_can_make_the_router_take_another_heading() -> None:
    """When a tack costs time, the router may choose a different heading (SCRUM-1207)."""
    finish = ("F", 48.0 + 0.2 / 60.0, -122.0)

    def sail(penalty: float) -> Route:
        return route(
            START,
            finish,
            TACKING_POLAR,
            NORTH_WIND,
            starts_at=START_AT,
            step_seconds=40.0,
            cell_nm=0.05,
            heading_step_deg=45.0,
            max_turn_deg=90.0,
            max_steps=500,
            tack_gybe_penalty_seconds=penalty,
        )

    plain = sail(0.0)
    charged = sail(180.0)

    assert [point.heading_deg for point in charged.points] != [
        point.heading_deg for point in plain.points
    ]
    assert charged.arrived_at > plain.arrived_at
    assert _penalty_warning(charged.warnings) == (
        "1 tack charged the tack/gybe time of 180 s each, 180 s added to the route"
    )


def test_tack_gybe_penalty_is_validated_in_seconds() -> None:
    """A penalty outside 0 to 180 seconds is refused by the field's name (SCRUM-1207)."""
    with pytest.raises(ValueError, match="Tack/gybe time"):
        route(
            START,
            FINISH,
            FLAT,
            HeldField(CALM),
            starts_at=START_AT,
            tack_gybe_penalty_seconds=-1,
        )
    with pytest.raises(ValueError, match="Tack/gybe time"):
        route(
            START,
            FINISH,
            FLAT,
            HeldField(CALM),
            starts_at=START_AT,
            tack_gybe_penalty_seconds=181,
        )
    with pytest.raises(ValueError, match="Tack/gybe time"):
        route_course(
            [START, FINISH],
            FLAT,
            HeldField(CALM),
            DEFAULT_RULES,
            starts_at=START_AT,
            tack_gybe_penalty_seconds=181,
        )


def test_a_routed_plan_carries_the_penalty_warning_and_extra_time() -> None:
    """A routed plan shows the penalty in its arrival and warning (SCRUM-1207)."""
    # Due north into a northerly on a polar with no 0° column: the leg is sailed by tacking
    # (SCRUM-1479), so every tack on the line is charged.
    marks = [START, ("F", 48.0 + 0.1 / 60.0, -122.0)]

    def plan(penalty: int) -> RoutedCourse:
        return route_course(
            marks,
            J120,
            NORTH_WIND,
            DEFAULT_RULES,
            starts_at=START_AT,
            step_seconds=40.0,
            cell_nm=0.05,
            heading_step_deg=45.0,
            max_turn_deg=90.0,
            max_steps=500,
            tack_gybe_penalty_seconds=penalty,
        )

    plain = plan(0)
    charged = plan(60)

    tacks = sum(1 for item in plain.plan.legs[0].manoeuvres if item.kind == "tack")
    assert tacks >= 1
    assert charged.arrived_at == plain.arrived_at + timedelta(seconds=60 * tacks)
    plural = "" if tacks == 1 else "s"
    assert _penalty_warning(charged.legs[0].warnings) == (
        f"{tacks} tack{plural} charged the tack/gybe time of 60 s each, "
        f"{60 * tacks} s added to the route"
    )


def test_an_upwind_leg_tacks_inside_the_polar_edge() -> None:
    """A dead beat is sailed by tacking; no track point after the start sits inside the edge
    (SCRUM-1479)."""
    marks = [START, ("North", 48.03, -122.0)]
    result = route_course(
        marks,
        J120,
        HeldField(Conditions(0.0, 10.0, 90.0, 0.0)),
        DEFAULT_RULES,
        starts_at=START_AT,
    )

    leg = result.plan.legs[0]
    tacks = [item for item in leg.manoeuvres if item.kind == "tack"]
    assert len(tacks) >= 1
    assert not any(item.kind == "gybe" for item in leg.manoeuvres)
    angles = [point.twa_deg for point in leg.points[1:]]
    assert all(angle is not None and J120.twa[0] - 1e-6 <= angle for angle in angles)
    assert all(angle is not None and angle <= J120.twa[-1] + 1e-6 for angle in angles)
    kind_waypoints = [waypoint for waypoint in result.plan.waypoints if waypoint.kind == "tack"]
    assert len(kind_waypoints) == len(tacks)
    track = {(point.latitude, point.longitude) for point in leg.points}
    assert all((waypoint.latitude, waypoint.longitude) in track for waypoint in kind_waypoints)
    assert not any("needs a tack" in warning for warning in leg.warnings)
    assert any("were refused" in warning for warning in leg.warnings)


def test_a_dead_run_gybes_inside_the_polar_edge() -> None:
    """A dead run is sailed by gybing instead of sailing straight downwind (SCRUM-1479)."""
    marks = [START, ("South", 47.97, -122.0)]
    result = route_course(
        marks,
        J120,
        HeldField(Conditions(0.0, 10.0, 90.0, 0.0)),
        DEFAULT_RULES,
        starts_at=START_AT,
    )

    leg = result.plan.legs[0]
    assert any(item.kind == "gybe" for item in leg.manoeuvres)
    angles = [point.twa_deg for point in leg.points[1:]]
    assert all(angle is not None and angle <= J120.twa[-1] + 1e-6 for angle in angles)
    assert any(waypoint.kind == "gybe" for waypoint in result.plan.waypoints)


def test_a_beat_the_current_beats_is_refused_by_the_horizon_not_by_the_step() -> None:
    """A board that makes no ground against the current is searched and runs out of horizon
    (SCRUM-1479)."""
    marks = [START, ("North", 48.03, -122.0)]
    with pytest.raises(ValueError, match="did not reach"):
        route_course(
            marks,
            J120,
            HeldField(Conditions(0.0, 10.0, 180.0, 6.0)),
            DEFAULT_RULES,
            starts_at=START_AT,
            max_steps=20,
        )


def test_a_beam_reach_in_a_current_as_fast_as_the_boat_still_steps_by_the_boat() -> None:
    """A current that cancels the slowest heading leaves the boat's own speed to size the step."""
    result = route_course(
        [START, FINISH],
        FLAT,
        HeldField(Conditions(0.0, 10.0, 90.0, 6.0)),
        DEFAULT_RULES,
        starts_at=START_AT,
    )
    assert result.plan.legs[0].distance_nm > 1.8
