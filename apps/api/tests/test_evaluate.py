"""The fixed-track evaluator: geometry, the walk, the crossover table and every refusal."""

from __future__ import annotations

import math
from datetime import UTC, datetime, timedelta

import pytest

from app.evaluate import (
    DEFAULT_RULES,
    GAP_SENTENCE,
    Conditions,
    SailRule,
    _minutes,
    _walk_series,
    bearing_deg,
    called_for_sail,
    carried_rules,
    default_rules_for,
    evaluate,
    headsail_for,
    nearest_sail,
    rules_for_inventory,
    sail_plan,
    sail_warnings,
)
from app.geo import distance_nm
from app.polars import PolarTable, generic_j120
from app.weather import ConditionsSeries, CurrentSample, WindSample, conditions_series

START = datetime(2026, 11, 7, 16, 0, tzinfo=UTC)
POLAR = PolarTable.from_points(generic_j120())

# A due-east leg from Puget Sound: the bearings below are exact, which keeps the TWA assertions
# readable. 0.1° of longitude at this latitude is about four miles.
EAST_COURSE = (("Start", 48.0, -122.0), ("East mark", 48.0, -121.9))
# Two legs: due east (90° TWA in a northerly) then about 127° (a reach the kites cover).
TWO_LEG_COURSE = (
    ("Start", 48.0, -122.0),
    ("East mark", 48.0, -121.9),
    ("South-east mark", 47.95, -121.8),
)
# A leg due north, for the TWA-from-the-wind assertions.
NORTH_COURSE = (("Start", 48.0, -122.0), ("North mark", 48.1, -122.0))


def _conditions(
    wind_from: float = 90.0, wind: float = 12.0, set_to: float = 0.0, drift: float = 0.0
) -> Conditions:
    """One wind and one current, with a northerly beam reach as the default."""
    return Conditions(
        wind_from_deg=wind_from,
        wind_knots=wind,
        current_set_deg=set_to,
        current_drift_knots=drift,
    )


def test_bearing_and_distance_are_right_on_a_known_pair() -> None:
    """A north-east leg at 48°N: shorter east than north, so the bearing sits below 45°."""
    bearing = bearing_deg((48.5, -122.9), (48.6, -122.8))
    assert 30.0 < bearing < 45.0
    assert 7.0 < distance_nm((48.5, -122.9), (48.6, -122.8)) < 7.4


def test_arrival_times_are_monotonic_and_every_leg_has_a_sail() -> None:
    """The acceptance criterion: a schedule that runs forwards, with no leg left without a sail."""
    plan = evaluate(TWO_LEG_COURSE, POLAR, _conditions(), starts_at=START)
    arrivals = [leg.arrived_at for leg in plan.legs]
    assert arrivals == sorted(arrivals)
    assert all(leg.arrived_at > leg.started_at for leg in plan.legs)
    assert all(leg.sail for leg in plan.legs)
    assert plan.arrived_at == plan.legs[-1].arrived_at
    assert plan.distance_nm == pytest.approx(sum(leg.distance_nm for leg in plan.legs))
    assert plan.duration_seconds > 0


def test_twa_is_measured_from_the_wind() -> None:
    """A northward course under a northerly, an easterly and a southerly is 0°, 90° and 180°."""
    for wind_from, expected in ((0.0, 0.0), (90.0, 90.0), (180.0, 180.0)):
        plan = evaluate(NORTH_COURSE, POLAR, _conditions(wind_from=wind_from), starts_at=START)
        assert plan.legs[0].twa_deg == pytest.approx(expected, abs=0.01)


def test_a_current_along_the_leg_changes_the_time() -> None:
    """Setting with the boat adds to the speed made good; setting against it subtracts."""
    with_help = evaluate(NORTH_COURSE, POLAR, _conditions(set_to=0.0, drift=1.0), starts_at=START)
    against = evaluate(NORTH_COURSE, POLAR, _conditions(set_to=180.0, drift=1.0), starts_at=START)
    leg_help, leg_against = with_help.legs[0], against.legs[0]
    assert leg_help.ground_speed_knots == pytest.approx(leg_help.boat_speed_knots + 1.0, abs=1e-3)
    assert leg_against.ground_speed_knots == pytest.approx(
        leg_against.boat_speed_knots - 1.0, abs=1e-3
    )
    assert with_help.duration_seconds < against.duration_seconds


def test_a_leg_inside_the_polar_range_is_flagged_and_still_planned() -> None:
    """40° is off the seed's 52–150° grid: the clamped speed is used, and the leg is named."""
    course = (("Start", 48.0, -122.0), ("Upwind mark", 48.07, -122.04))
    plan = evaluate(course, POLAR, _conditions(wind_from=0.0), starts_at=START)
    leg = plan.legs[0]
    assert leg.outside_range is True
    assert leg.twa_deg < 52.0
    assert any("leg 1" in warning and "needs a tack" in warning for warning in plan.warnings)


def test_a_flagged_leg_owns_the_warning_that_names_it() -> None:
    """The screen shows a warning beside its row, so the leg carries the sentence as well."""
    course = (
        ("Start", 48.0, -122.0),
        ("Upwind mark", 48.07, -122.04),
        ("Reach mark", 48.07, -121.9),
    )
    plan = evaluate(
        course, POLAR, _conditions(wind_from=0.0), starts_at=START, course_kind="verified"
    )
    assert [leg.index for leg in plan.legs if leg.warnings] == [1]
    owned = plan.legs[0].warnings
    assert len(owned) == 1
    assert "leg 1" in owned[0]
    assert "needs a tack" in owned[0]
    # The flat list still says it once, in leg order, for the GPX, the CSV and the JSON.
    assert owned[0] in plan.warnings


def test_a_clean_plan_leaves_every_leg_unwarned() -> None:
    """A beam reach inside the polar carries nothing, on the leg or on the plan."""
    plan = evaluate(
        EAST_COURSE, POLAR, _conditions(wind_from=0.0), starts_at=START, course_kind="verified"
    )
    assert plan.warnings == ()
    assert [leg.warnings for leg in plan.legs] == [()]


def test_a_sail_within_the_margin_is_kept() -> None:
    """A kite a hundredth better than the jib does not earn a change."""
    rules = (
        SailRule("Steady", 0.0, 180.0, 0.0, 60.0, 1.00),
        SailRule("Kite", 100.0, 180.0, 0.0, 60.0, 1.01),
    )
    plan = evaluate(TWO_LEG_COURSE, POLAR, _conditions(wind_from=0.0), rules, starts_at=START)
    assert [leg.sail for leg in plan.legs] == ["Main + Steady", "Main + Steady"]


def test_a_sail_that_earns_the_change_is_switched_to() -> None:
    """A kite five percent better is worth a change, and the schedule says so."""
    rules = (
        SailRule("Steady", 0.0, 180.0, 0.0, 60.0, 1.00),
        SailRule("Kite", 100.0, 180.0, 0.0, 60.0, 1.05),
    )
    plan = evaluate(TWO_LEG_COURSE, POLAR, _conditions(wind_from=0.0), rules, starts_at=START)
    assert [leg.sail for leg in plan.legs] == ["Main + Steady", "Main + Kite"]


def test_a_sail_outside_its_own_band_is_replaced() -> None:
    """When the sail in force has no rule where the leg now points, the margin cannot apply."""
    rules = (
        SailRule("Jib", 0.0, 100.0, 0.0, 60.0, 1.00),
        SailRule("Kite", 100.0, 180.0, 0.0, 60.0, 1.0001),
    )
    plan = evaluate(TWO_LEG_COURSE, POLAR, _conditions(wind_from=0.0), rules, starts_at=START)
    assert [leg.sail for leg in plan.legs] == ["Main + Jib", "Main + Kite"]


def test_a_plan_names_the_main_with_the_headsail_it_cannot_fly_without() -> None:
    """An upwind leg is not the main alone: the crew flies its biggest headsail (SCRUM-867)."""
    course = (("Start", 48.0, -122.0), ("Upwind mark", 48.05, -122.0))
    everything = [
        "Mainsail",
        "Genoa 1",
        "Genoa 2",
        "Genoa 3",
        "Genoa 4",
        "Spinnaker light",
        "Spinnaker medium",
        "Spinnaker heavy",
    ]
    plan = evaluate(
        course,
        POLAR,
        _conditions(wind_from=0.0),
        default_rules_for(everything),
        starts_at=START,
    )
    assert plan.legs[0].sail == "Main + Genoa 1"


def test_a_boat_with_two_headsails_flies_the_bigger_of_them_upwind() -> None:
    """The largest headsail carried is the one whose band reaches farthest aft (SCRUM-867)."""
    course = (("Start", 48.0, -122.0), ("Upwind mark", 48.05, -122.0))
    plan = evaluate(
        course,
        POLAR,
        _conditions(wind_from=0.0),
        default_rules_for(["Mainsail", "Genoa 2", "Genoa 3"]),
        starts_at=START,
    )
    assert plan.legs[0].sail == "Main + Genoa 2"


def test_a_boat_carrying_no_headsail_still_plans_upwind() -> None:
    """With nothing to fly with it, the plan is the main alone rather than a refusal (SCRUM-867)."""
    course = (("Start", 48.0, -122.0), ("Upwind mark", 48.05, -122.0))
    plan = evaluate(
        course,
        POLAR,
        _conditions(wind_from=0.0),
        default_rules_for(["Mainsail"]),
        starts_at=START,
    )
    assert plan.legs[0].sail == "Main"


def test_a_run_names_the_kite_the_boat_carries() -> None:
    """Downwind the plan is the main with a kite, named as the boat names it (SCRUM-867)."""
    course = (("Start", 48.0, -122.0), ("Run mark", 47.95, -122.0))
    plan = evaluate(
        course,
        POLAR,
        _conditions(wind_from=0.0, wind=12.0),
        default_rules_for(
            [
                "Mainsail",
                "Genoa 1",
                "Genoa 2",
                "Genoa 3",
                "Genoa 4",
                "Spinnaker light",
                "Spinnaker medium",
                "Spinnaker heavy",
            ]
        ),
        starts_at=START,
    )
    assert plan.legs[0].sail == "Main + Spinnaker light"


def test_the_plan_string_stands_for_the_main_and_what_flies_with_it() -> None:
    """One formatter, so no reader has to decide how a leg's sail is spelled (SCRUM-867)."""
    assert sail_plan("Genoa 1") == "Main + Genoa 1"
    assert sail_plan(" J1 ") == "Main + J1"
    assert sail_plan("Mainsail") == "Main"
    assert headsail_for(DEFAULT_RULES) == "Genoa 1"
    assert headsail_for((DEFAULT_RULES[0],)) is None


def test_the_step_size_does_not_change_the_arrival_beyond_one_step() -> None:
    """The walk is an integration, but a constant ground speed makes it timeless to the step."""
    coarse = evaluate(TWO_LEG_COURSE, POLAR, _conditions(), starts_at=START, step_seconds=60.0)
    fine = evaluate(TWO_LEG_COURSE, POLAR, _conditions(), starts_at=START, step_seconds=0.5)
    assert abs(coarse.duration_seconds - fine.duration_seconds) <= 1.0


def test_the_default_table_covers_every_angle_of_a_round_trip() -> None:
    """The starting crossover table must have a sail for every leg of a full circle."""
    angles = (0.0, 52.0, 70.0, 90.0, 110.0, 130.0, 160.0, 180.0)
    for twa in angles:
        assert any(rule.covers(twa, 12.0) for rule in DEFAULT_RULES), twa


def test_a_duplicate_mark_is_refused() -> None:
    """The same point twice is not a leg, and a zero-length leg divides by nothing useful."""
    course = (("Start", 48.0, -122.0), ("Start again", 48.0, -122.0))
    with pytest.raises(ValueError, match="leg 1 .* shorter than a metre"):
        evaluate(course, POLAR, _conditions(), starts_at=START)


def test_a_course_with_one_mark_is_refused() -> None:
    """A course is legs; one point has none."""
    with pytest.raises(ValueError, match="at least two marks"):
        evaluate((("Start", 48.0, -122.0),), POLAR, _conditions(), starts_at=START)


def test_a_naive_start_is_refused() -> None:
    """A start without a timezone cannot be compared with anything, so it is not accepted."""
    with pytest.raises(ValueError, match="timezone"):
        evaluate(TWO_LEG_COURSE, POLAR, _conditions(), starts_at=datetime(2026, 11, 7, 16, 0))


@pytest.mark.parametrize("step", [0.0, -5.0, math.inf])
def test_a_bad_step_is_refused(step: float) -> None:
    """A step of zero or less never advances; an infinite one never lands."""
    with pytest.raises(ValueError, match="positive number of seconds"):
        evaluate(TWO_LEG_COURSE, POLAR, _conditions(), starts_at=START, step_seconds=step)


@pytest.mark.parametrize("margin", [-0.1, 1.0])
def test_a_bad_change_margin_is_refused(margin: float) -> None:
    """A margin outside [0, 1) is not a comparison between two factors."""
    with pytest.raises(ValueError, match="change margin"):
        evaluate(TWO_LEG_COURSE, POLAR, _conditions(), starts_at=START, change_margin=margin)


def test_an_empty_crossover_table_is_refused() -> None:
    """With no rules there is no sail, and a schedule without a sail is not a schedule."""
    with pytest.raises(ValueError, match="crossover table is empty"):
        evaluate(TWO_LEG_COURSE, POLAR, _conditions(), (), starts_at=START)


def test_a_leg_with_no_covering_rule_is_refused_by_name() -> None:
    """A table that only knows about downwind legs cannot sail a reach, and says which leg."""
    rules = (SailRule("Kite", 150.0, 180.0, 0.0, 60.0, 1.05),)
    with pytest.raises(ValueError, match="leg 1: no crossover rule covers"):
        evaluate(NORTH_COURSE, POLAR, _conditions(wind_from=0.0), rules, starts_at=START)


def test_a_walked_plan_keeps_its_conditions_note() -> None:
    """The straight-line fallback carries the conditions note with its warnings (SCRUM-1465)."""
    plan = evaluate(
        NORTH_COURSE,
        POLAR,
        _conditions(wind_from=0.0),
        DEFAULT_RULES,
        starts_at=START,
        conditions_note="conditions: recorded forecast, retrieved 2026-11-07T12:00Z.",
    )
    assert plan.warnings[-1] == "conditions: recorded forecast, retrieved 2026-11-07T12:00Z."


def test_a_leg_that_cannot_be_made_good_is_a_gap_and_the_plan_goes_on() -> None:
    """Nine knots of current against an eight-knot boat is a hole, not a refusal (SCRUM-1105)."""
    course = (
        ("Start", 48.0, -122.0),
        ("North mark", 48.1, -122.0),
        ("East finish", 48.1, -121.9),
    )
    plan = evaluate(course, POLAR, _conditions(set_to=180.0, drift=9.0), starts_at=START)

    assert [gap.index for gap in plan.gaps] == [1]
    assert plan.gaps[0].from_waypoint == "M01"
    assert plan.gaps[0].to_waypoint == "M02"
    assert "through the water against" in plan.gaps[0].reason
    # The hole itself is named as one, and the clock does not move across it.
    assert plan.legs[0].state == "gap"
    assert plan.legs[0].arrived_at == plan.legs[0].started_at
    assert any("is a gap" in warning for warning in plan.legs[0].warnings)
    # The leg after it can be sailed, so it is a guess, and says so in the owner's words.
    assert plan.legs[1].state == "provisional"
    assert GAP_SENTENCE in plan.warnings


class _Land:
    """A land grid with a strip of coast across the middle of a northward leg (SCRUM-1107)."""

    source = "a test land grid"

    @property
    def retrieved_at(self) -> datetime:
        """The day this invented grid was taken, so it answers the protocol the check reads."""
        return START

    def is_land(self, latitude: float, longitude: float) -> bool:
        return 48.04 < latitude < 48.06


class _Shallow:
    """A depth grid that records 3 m everywhere, where this boat needs 6 m (SCRUM-1107)."""

    source = "a test depth grid"
    draft_m = 2.0

    @property
    def required_m(self) -> float:
        return self.draft_m * 3.0

    def covers(self, latitude: float, longitude: float) -> bool:
        return True

    def shallow(self, latitude: float, longitude: float) -> float | None:
        return 3.0


def test_a_leg_that_crosses_land_is_a_gap_and_names_the_grid() -> None:
    """A track over a coast is a hole like a current the boat cannot beat (SCRUM-1107)."""
    plan = evaluate(NORTH_COURSE, POLAR, _conditions(), starts_at=START, land=_Land())

    assert [gap.index for gap in plan.gaps] == [1]
    assert "crosses land" in plan.gaps[0].reason
    assert "a test land grid" in plan.gaps[0].reason
    assert plan.legs[0].state == "gap"
    assert any("is a gap" in warning for warning in plan.legs[0].warnings)
    assert GAP_SENTENCE in plan.warnings


def test_a_leg_over_shallow_water_is_a_gap_and_says_what_the_boat_needs() -> None:
    """Three metres under a boat that needs six is a hole, not a pleasant afternoon (SCRUM-1107)."""
    plan = evaluate(NORTH_COURSE, POLAR, _conditions(), starts_at=START, depth=_Shallow())

    assert [gap.index for gap in plan.gaps] == [1]
    assert "shallower than the 6.0 m this boat needs" in plan.gaps[0].reason
    assert plan.legs[0].state == "gap"
    assert GAP_SENTENCE in plan.warnings


def test_a_land_gap_leaves_the_leg_after_it_estimated() -> None:
    """The plan goes on after land as after a current: the next leg is a guess (SCRUM-1107)."""
    course = (
        ("Start", 48.0, -122.0),
        ("North mark", 48.1, -122.0),
        ("East finish", 48.1, -121.9),
    )
    plan = evaluate(course, POLAR, _conditions(), starts_at=START, land=_Land())

    assert plan.legs[0].state == "gap"
    assert plan.legs[1].state == "provisional"
    assert plan.arrived_at > plan.legs[1].started_at


def test_no_grids_means_no_water_refusal() -> None:
    """An API with no grid to read plans the water it cannot see, unchanged (SCRUM-1107)."""
    plan = evaluate(NORTH_COURSE, POLAR, _conditions(), starts_at=START)

    assert plan.gaps == ()
    assert plan.legs[0].state == "planned"


def test_a_plan_with_no_gap_says_nothing_about_estimates() -> None:
    """A course the water lets the boat sail carries no gap and no estimate sentence."""
    plan = evaluate(NORTH_COURSE, POLAR, _conditions(set_to=180.0, drift=0.5), starts_at=START)
    assert plan.gaps == ()
    assert all(leg.state == "planned" for leg in plan.legs)
    assert GAP_SENTENCE not in plan.warnings


@pytest.mark.parametrize(
    ("keyword", "value", "message"),
    [
        ("wind_from_deg", 360.1, "wind direction"),
        ("wind_from_deg", math.nan, "wind direction"),
        ("wind_knots", 0.0, "wind speed"),
        ("current_set_deg", -1.0, "current set"),
        ("current_set_deg", 360.1, "current set"),
        ("current_drift_knots", -0.5, "current drift"),
    ],
)
def test_conditions_are_validated(keyword: str, value: float, message: str) -> None:
    """A vector that is off the compass, still or not a number is refused before it is used."""
    arguments = {
        "wind_from_deg": 90.0,
        "wind_knots": 12.0,
        "current_set_deg": 0.0,
        "current_drift_knots": 0.0,
        **{keyword: value},
    }
    with pytest.raises(ValueError, match=message):
        Conditions(**arguments)


def test_north_given_as_360_is_the_same_direction_as_0() -> None:
    """A source that calls due north 360° is read, not refused (SCRUM-1083)."""
    conditions = Conditions(
        wind_from_deg=360.0, wind_knots=12.0, current_set_deg=360.0, current_drift_knots=0.5
    )
    assert conditions.wind_from_deg == 0.0
    assert conditions.current_set_deg == 0.0
    # The plan reads the same numbers, so a refusal is not moved into the walk.
    plan = evaluate(NORTH_COURSE, POLAR, conditions, starts_at=START)
    assert plan.legs[0].current_set_deg == 0.0
    assert plan.legs[0].wind_from_deg == 0.0


def test_a_rule_that_cannot_match_is_refused() -> None:
    """The invalid rules above are built and refused; this checks each message separately."""
    cases = (
        (("", 0.0, 180.0, 0.0, 60.0, 1.0), "needs a sail"),
        (("Kite", 0.0, 180.0, 0.0, 60.0, 0.0), "must be positive"),
        (("Kite", 0.0, 200.0, 0.0, 60.0, 1.0), "is not inside 0–180"),
        (("Kite", 100.0, 80.0, 0.0, 60.0, 1.0), "is not inside 0–180"),
        (("Kite", 0.0, 180.0, 20.0, 10.0, 1.0), "is not ordered"),
        (("Kite", 0.0, 180.0, 0.0, math.inf, 1.0), "not a finite number"),
    )
    for arguments, message in cases:
        with pytest.raises(ValueError, match=message):
            SailRule(*arguments)


def test_an_unverified_course_warns_but_plans() -> None:
    """Planning from the published course is allowed; pretending it was verified is not."""
    plan = evaluate(TWO_LEG_COURSE, POLAR, _conditions(), starts_at=START, course_kind="official")
    assert plan.course_kind == "official"
    assert any("not verified by the crew" in warning for warning in plan.warnings)
    verified = evaluate(
        TWO_LEG_COURSE, POLAR, _conditions(), starts_at=START, course_kind="verified"
    )
    assert not any("not verified" in warning for warning in verified.warnings)


def test_a_leg_past_the_downwind_edge_names_the_edge_it_used() -> None:
    """157° is past the seed's 150°: still sailable, but the speed is the edge's, and it says so."""
    course = (("Start", 48.0, -122.0), ("Run mark", 47.95, -121.97))
    plan = evaluate(course, POLAR, _conditions(wind_from=0.0), starts_at=START)
    leg = plan.legs[0]
    assert leg.outside_range is True
    assert leg.twa_deg > 150.0
    assert any("nearest edge" in warning for warning in plan.warnings)


def test_a_supplied_rule_naming_an_absent_sail_is_refused() -> None:
    """A table someone wrote down is a statement about this boat: a missing sail is a mistake."""
    rules = (SailRule("Code zero", 0.0, 180.0, 0.0, 60.0, 1.0),)
    with pytest.raises(ValueError, match="'Code zero'"):
        rules_for_inventory(rules, ["Mainsail", "Genoa 3"], require_all=True)


def test_the_default_table_keeps_only_the_sails_on_board() -> None:
    """A boat with two of the eight sails plans with the rules for those two, in table order."""
    kept = rules_for_inventory(DEFAULT_RULES, ["Mainsail", "Genoa 3"])
    assert [rule.sail for rule in kept] == ["Mainsail", "Genoa 3", "Genoa 3"]


def test_a_table_with_nothing_in_common_is_refused_even_when_not_strict() -> None:
    """Filtering that keeps nothing is a refusal, not a plan with no sails."""
    rules = (SailRule("Code zero", 0.0, 180.0, 0.0, 60.0, 1.0),)
    with pytest.raises(ValueError, match="inventory is Mainsail"):
        rules_for_inventory(rules, ["Mainsail"])


def test_an_empty_inventory_is_refused() -> None:
    """A boat with no sails on its profile cannot be given one."""
    with pytest.raises(ValueError, match="carries no sails"):
        rules_for_inventory(DEFAULT_RULES, ["", "   "])


def test_a_plan_samples_the_series_at_each_legs_start_time() -> None:
    """A forecast that builds between the marks is read where each leg begins, not at the gun."""
    series = conditions_series(
        (
            WindSample(at=START, from_deg=90.0, knots=8.0),
            WindSample(at=START + timedelta(hours=3), from_deg=90.0, knots=20.0),
        ),
        (
            CurrentSample(at=START, set_deg=0.0, drift_knots=0.0),
            CurrentSample(at=START + timedelta(hours=3), set_deg=0.0, drift_knots=0.0),
        ),
    )
    sampled = evaluate(TWO_LEG_COURSE, POLAR, series, starts_at=START)
    assert sampled.legs[0].tws_knots == pytest.approx(8.0)
    assert sampled.legs[1].tws_knots > sampled.legs[0].tws_knots
    # The same course on one reading would give both legs the same wind.
    held = evaluate(TWO_LEG_COURSE, POLAR, _conditions(wind_from=90.0, wind=8.0), starts_at=START)
    assert held.legs[0].tws_knots == held.legs[1].tws_knots == 8.0


# 0.5° of longitude at 48°N is about 20 nm, so this leg outlasts two model hours at 7 kn.
LONG_COURSE = (("Start", 48.0, -122.0), ("Far east mark", 48.0, -121.5))


def _building_series() -> ConditionsSeries:
    """Three hours of wind that build from 8 to 20 kn at a steady heading (SCRUM-1103)."""
    return conditions_series(
        (
            WindSample(at=START, from_deg=90.0, knots=8.0),
            WindSample(at=START + timedelta(hours=3), from_deg=90.0, knots=20.0),
        ),
        (
            CurrentSample(at=START, set_deg=0.0, drift_knots=0.0),
            CurrentSample(at=START + timedelta(hours=3), set_deg=0.0, drift_knots=0.0),
        ),
    )


def test_a_leg_longer_than_a_model_hour_reads_a_different_wind_at_each_end() -> None:
    """The boat reads the hours either side of its own moment, so the far end reads more wind."""
    plan = evaluate(LONG_COURSE, POLAR, _building_series(), starts_at=START, course_kind="verified")
    leg = plan.legs[0]
    assert leg.tws_knots == pytest.approx(8.0)
    assert leg.end_tws_knots is not None
    assert leg.end_tws_knots > leg.tws_knots
    # The hand-check: the two posted hours either side of the arrival, interpolated by time.
    hours = (leg.arrived_at - START).total_seconds() / 3600.0
    assert leg.end_tws_knots == pytest.approx(8.0 + hours / 3.0 * 12.0, abs=0.02)
    # The end direction is the same posted heading at both ends.
    assert leg.end_wind_from_deg == pytest.approx(90.0, abs=0.01)


def _backing_series() -> ConditionsSeries:
    """An hour of wind that backs from a beam reach to a run (SCRUM-1104)."""
    return conditions_series(
        (
            WindSample(at=START, from_deg=90.0, knots=12.0),
            WindSample(at=START + timedelta(hours=1), from_deg=160.0, knots=12.0),
        ),
        (
            CurrentSample(at=START, set_deg=0.0, drift_knots=0.0),
            CurrentSample(at=START + timedelta(hours=1), set_deg=0.0, drift_knots=0.0),
        ),
    )


def test_a_leg_whose_wind_backs_changes_sail_inside_the_leg_and_names_the_point() -> None:
    """The sail is assessed at every step: a beam reach that backs to a run earns the kite."""
    plan = evaluate(NORTH_COURSE, POLAR, _backing_series(), starts_at=START, course_kind="verified")
    leg = plan.legs[0]
    assert leg.sail == "Main + Genoa 2"
    # The wind sweeps through the table, so the leg changes twice: to the big headsail, then to
    # the kite. Each change is placed where it happens, in order.
    assert [change.sail for change in leg.sail_changes] == [
        "Main + Genoa 1",
        "Main + Spinnaker light",
    ]
    previous = 0.0
    for change in leg.sail_changes:
        assert 0.0 < change.distance_nm < leg.distance_nm
        assert change.from_seconds > 0.0
        assert change.distance_nm > previous
        previous = change.distance_nm
        # Its point is on the leg's chord, at the fraction of the leg it was reached.
        assert change.latitude == pytest.approx(
            NORTH_COURSE[0][1]
            + (NORTH_COURSE[1][1] - NORTH_COURSE[0][1]) * change.distance_nm / leg.distance_nm,
            abs=1e-5,
        )
    # The schedule says it in words as well, so a reader of the JSON and a reader of the screen
    # are told the same thing about the same leg.
    assert any("changes to Main + Spinnaker light" in warning for warning in leg.warnings), (
        leg.warnings
    )


def test_a_change_more_than_an_hour_in_reads_in_hours_and_minutes() -> None:
    """A long leg's change reads `1 h 05 min`, not `65 min`."""
    assert _minutes(45 * 60) == "45 min"
    assert _minutes(65 * 60) == "1 h 05 min"


def test_a_wind_no_rule_covers_keeps_the_sail_in_force() -> None:
    """Past every band the leg still sails: it holds the sail it has rather than refusing."""
    rules = (SailRule("Genoa 3", 0.0, 180.0, 0.0, 10.0, 1.00),)
    plan = evaluate(
        NORTH_COURSE,
        POLAR,
        _building_series(),
        rules,
        starts_at=START,
        course_kind="verified",
    )
    assert plan.legs[0].sail == "Main + Genoa 3"
    assert plan.legs[0].sail_changes == ()


def test_a_steady_wind_keeps_one_sail_to_the_mark() -> None:
    """No change is invented: the sail the leg starts with lasts to its end."""
    steady = conditions_series(
        (
            WindSample(at=START, from_deg=90.0, knots=12.0),
            WindSample(at=START + timedelta(hours=1), from_deg=90.0, knots=12.0),
        ),
        (
            CurrentSample(at=START, set_deg=0.0, drift_knots=0.0),
            CurrentSample(at=START + timedelta(hours=1), set_deg=0.0, drift_knots=0.0),
        ),
    )
    plan = evaluate(NORTH_COURSE, POLAR, steady, starts_at=START, course_kind="verified")
    assert plan.legs[0].sail_changes == ()
    assert not any("changes to" in warning for warning in plan.legs[0].warnings)


def test_a_change_inside_the_margin_is_refused_and_the_plan_says_so() -> None:
    """The margin is the change penalty: a 1% gain does not bring the sail down, and is named."""
    rules = (
        SailRule("Genoa 3", 0.0, 180.0, 0.0, 60.0, 1.00),
        SailRule("Spinnaker heavy", 120.0, 180.0, 10.0, 60.0, 1.01),
    )
    plan = evaluate(
        NORTH_COURSE,
        POLAR,
        _backing_series(),
        rules,
        starts_at=START,
        course_kind="verified",
    )
    leg = plan.legs[0]
    assert leg.sail == "Main + Genoa 3"
    assert leg.sail_changes == ()
    assert any(
        "keeps Main + Genoa 3" in warning and "inside the 2% change margin" in warning
        for warning in leg.warnings
    ), leg.warnings


def test_the_arrival_follows_the_wind_that_builds_along_the_leg() -> None:
    """A building wind is sailed, not averaged at the gun: the leg is quicker than 8 kn would be."""
    plan = evaluate(LONG_COURSE, POLAR, _building_series(), starts_at=START, course_kind="verified")
    steady = evaluate(LONG_COURSE, POLAR, _conditions(wind_from=90.0, wind=8.0), starts_at=START)
    assert plan.duration_seconds < steady.duration_seconds
    assert plan.legs[0].ground_speed_knots > steady.legs[0].ground_speed_knots
    # A plan on one reading carries no end figures: there is only one reading.
    assert steady.legs[0].end_tws_knots is None


def test_the_direction_interpolates_the_short_way_round_the_compass() -> None:
    """350° and 10° average to 0°, not 180°: the boat reads a northerly an hour in."""
    series = conditions_series(
        (
            WindSample(at=START, from_deg=350.0, knots=10.0),
            WindSample(at=START + timedelta(hours=2), from_deg=10.0, knots=10.0),
        ),
        (
            CurrentSample(at=START, set_deg=0.0, drift_knots=0.0),
            CurrentSample(at=START + timedelta(hours=2), set_deg=0.0, drift_knots=0.0),
        ),
    )
    # 4 nm at 4 kn is one hour, which is halfway between the two posted hours.
    walked = _walk_series(4.0, series, START, 5.0, lambda reading, moment, covered: 4.0)
    assert walked.end.wind_from_deg == pytest.approx(0.0)
    assert walked.end.wind_knots == pytest.approx(10.0)
    assert walked.short_at is None


def test_an_hour_into_the_plan_the_boat_reads_the_hours_after_the_start() -> None:
    """The series' own clock: an hour in, the boat reads the two hours that hold that moment."""
    series = _building_series()
    one_hour_in = series.at(START + timedelta(hours=1))
    assert one_hour_in.wind_knots == pytest.approx(12.0)


def test_the_boat_past_the_end_of_the_series_is_told_the_forecast_is_short() -> None:
    """Past the last hour the boat is told the forecast is short, and never given a zero."""
    series = conditions_series(
        (
            WindSample(at=START, from_deg=90.0, knots=10.0),
            WindSample(at=START + timedelta(hours=1), from_deg=90.0, knots=10.0),
        ),
        (
            CurrentSample(at=START, set_deg=0.0, drift_knots=0.0),
            CurrentSample(at=START + timedelta(hours=1), set_deg=0.0, drift_knots=0.0),
        ),
    )
    plan = evaluate(LONG_COURSE, POLAR, series, starts_at=START, course_kind="verified")
    leg = plan.legs[0]
    assert any("forecast is short" in warning for warning in leg.warnings)
    assert any("held rather than extrapolated" in warning for warning in leg.warnings)
    # The last hour is held, so the boat still makes way rather than reading a dead calm.
    assert leg.ground_speed_knots > 0
    assert leg.end_tws_knots == pytest.approx(10.0)


def test_a_current_that_stops_the_boat_mid_leg_makes_a_gap() -> None:
    """A leg the boat cannot make good halfway along is a gap, named with its leg (SCRUM-1105)."""
    series = conditions_series(
        (
            WindSample(at=START, from_deg=90.0, knots=12.0),
            WindSample(at=START + timedelta(hours=3), from_deg=90.0, knots=12.0),
        ),
        (
            CurrentSample(at=START, set_deg=270.0, drift_knots=0.0),
            CurrentSample(at=START + timedelta(hours=3), set_deg=270.0, drift_knots=40.0),
        ),
    )
    plan = evaluate(LONG_COURSE, POLAR, series, starts_at=START)
    assert [gap.index for gap in plan.gaps] == [1]
    assert "cannot be made good" in plan.gaps[0].reason
    assert plan.legs[0].state == "gap"
    assert GAP_SENTENCE in plan.warnings


def test_an_export_refuses_a_plan_with_a_gap_and_names_it() -> None:
    """A chartplotter cannot sail a hole, so no file is written while a gap is open (SCRUM-1105)."""
    from fastapi import HTTPException

    from app.evaluate import Gap, Plan
    from app.plans_api import refuse_a_gap

    plan = Plan(
        course_kind="verified",
        legs=(),
        distance_nm=0.0,
        duration_seconds=0.0,
        arrived_at=START,
        warnings=(GAP_SENTENCE,),
        gaps=(Gap(2, "M02", "M03", "the boat makes 2.00 kn through the water against 9.00 kn"),),
    )
    with pytest.raises(HTTPException) as raised:
        refuse_a_gap(plan)
    assert raised.value.status_code == 409
    assert "M02 -> M03" in str(raised.value.detail)
    assert "No file is written" in str(raised.value.detail)
    assert GAP_SENTENCE in str(raised.value.detail)


def test_an_export_of_a_sailable_plan_is_not_refused() -> None:
    """A plan with no gap leaves the exports alone."""
    from app.evaluate import Plan
    from app.plans_api import refuse_a_gap

    plan = Plan(
        course_kind="verified",
        legs=(),
        distance_nm=0.0,
        duration_seconds=0.0,
        arrived_at=START,
        warnings=(),
    )
    refuse_a_gap(plan)


def test_a_leg_past_the_end_of_the_series_is_flagged_and_held() -> None:
    """The nearest hour is used past the end, and the leg says that is what happened."""
    series = conditions_series(
        (WindSample(at=START, from_deg=0.0, knots=12.0),),
        (CurrentSample(at=START, set_deg=0.0, drift_knots=0.0),),
    )
    plan = evaluate(TWO_LEG_COURSE, POLAR, series, starts_at=START, course_kind="verified")
    # One posted hour is short for a leg of any length: the boat leaves it on the first step.
    assert any("forecast is short" in warning for warning in plan.legs[0].warnings)
    assert any("outside the posted series" in warning for warning in plan.legs[1].warnings)
    assert any("nearest hour is held" in warning for warning in plan.legs[1].warnings)


def test_a_calm_hour_in_the_series_is_refused_naming_the_leg() -> None:
    """A forecast hour of no wind is not a speed from zero; it is refused where it happens."""
    series = conditions_series(
        (WindSample(at=START, from_deg=0.0, knots=0.0),),
        (CurrentSample(at=START, set_deg=0.0, drift_knots=0.0),),
    )
    with pytest.raises(ValueError, match="leg 1: wind speed"):
        evaluate(TWO_LEG_COURSE, POLAR, series, starts_at=START)


def test_sail_names_match_case_and_whitespace() -> None:
    """A crew's ` Genoa 3 ` and a certificate's `genoa 3` are the same sail."""
    rules = (SailRule(" Genoa 3 ", 0.0, 180.0, 0.0, 60.0, 1.0),)
    kept = rules_for_inventory(rules, ["genoa 3"])
    assert [rule.sail for rule in kept] == [" Genoa 3 "]


# A boat that keeps the class's light and medium kites but no heavy one, and one with the lot.
NO_HEAVY = (
    "Mainsail",
    "Genoa 1",
    "Genoa 2",
    "Genoa 3",
    "Genoa 4",
    "Spinnaker light",
    "Spinnaker medium",
)
FULL = (*NO_HEAVY, "Spinnaker heavy")
# A run: due east with the wind from the west is 180° TWA, which is the kites' band.
RUN_COURSE = (("Start", 48.0, -122.0), ("Run mark", 48.0, -121.9))


def test_a_boat_without_a_heavy_kite_plans_above_20_kt_with_both_warnings() -> None:
    """The acceptance criterion: no refusal, and both sentences on the leg (SCRUM-976)."""
    plan = evaluate(
        RUN_COURSE,
        POLAR,
        _conditions(wind_from=270.0, wind=26.0),
        starts_at=START,
        inventory=NO_HEAVY,
    )
    leg = plan.legs[0]
    assert leg.sail == "Main + Spinnaker medium"
    assert any(
        "this leg flies Spinnaker medium instead of Spinnaker heavy" in warning
        and "which is not in the boat's inventory" in warning
        for warning in leg.warnings
    )
    assert any(
        "the wind is 26 kt, past the 20 kt design range of Spinnaker medium" in warning
        for warning in leg.warnings
    )
    # The GPX and the CSV read the plan's list, so every leg sentence is there too.
    assert set(leg.warnings) <= set(plan.warnings)


def test_a_boat_whose_inventory_matches_the_conditions_gets_no_sail_warning() -> None:
    """A locker that holds the band's sail is told nothing new (SCRUM-976)."""
    plan = evaluate(
        RUN_COURSE,
        POLAR,
        _conditions(wind_from=270.0, wind=16.0),
        starts_at=START,
        inventory=FULL,
    )
    assert plan.legs[0].sail == "Main + Spinnaker medium"
    assert not any("inventory" in warning for warning in plan.legs[0].warnings)
    assert not any("design range" in warning for warning in plan.legs[0].warnings)


def test_a_boat_whose_locker_names_none_of_the_table_keeps_the_table_choice() -> None:
    """A boat the table cannot describe still sails, and says the sail is not on board."""
    plan = evaluate(
        NORTH_COURSE,
        POLAR,
        _conditions(wind_from=270.0, wind=12.0),
        starts_at=START,
        inventory=["Code zero"],
    )
    assert any(
        "this leg flies Genoa 2, which is not in the boat's inventory" in warning
        for warning in plan.legs[0].warnings
    )


def test_the_default_table_stays_whole_and_the_inventory_decides_the_sail() -> None:
    """No trimming: a boat without a heavy kite keeps the rule and the leg warns (SCRUM-976)."""
    rules = default_rules_for(NO_HEAVY)
    assert len(rules) == len(DEFAULT_RULES)
    assert "Spinnaker heavy" in [rule.sail for rule in rules]
    # The upwind band still names the largest headsail the boat carries (SCRUM-867).
    assert rules[0].sail == "Genoa 1"
    assert "Spinnaker heavy" not in [rule.sail for rule in carried_rules(rules, NO_HEAVY)]


def test_the_nearest_sail_respects_the_angle_before_the_wind() -> None:
    """A run at 26 kt picks the medium kite, not a genoa that covers the wind upwind."""
    rules = carried_rules(DEFAULT_RULES, NO_HEAVY)
    nearest = nearest_sail(rules, 170.0, 26.0)
    assert nearest is not None
    assert nearest.sail == "Spinnaker medium"
    # A band that holds the wind is the nearest of all: at 110° TWA that is the genoa, and a
    # kite is never pulled upwind to cover the wind alone.
    inside = nearest_sail(rules, 110.0, 16.0)
    assert inside is not None and inside.sail == "Genoa 1"
    assert nearest_sail((), 170.0, 26.0) is None


def test_the_sail_warnings_are_none_when_no_rule_holds_the_conditions() -> None:
    """Two sentences at most, and none without an inventory or a called-for sail (SCRUM-976)."""
    rule = SailRule("Mainsail", 0.0, 52.0, 0.0, 60.0, 1.0)
    assert sail_warnings(1, "A", "B", rule, None, 8.0, None) == ()
    assert called_for_sail((rule,), 90.0, 8.0) is None
    assert sail_warnings(1, "A", "B", rule, rule, 8.0, ["Mainsail"]) == ()
    # The sail in force is on board but the one the conditions wanted is not.
    missing = SailRule("Code zero", 0.0, 180.0, 0.0, 60.0, 1.0)
    assert sail_warnings(1, "A", "B", missing, rule, 8.0, ["Mainsail"]) == (
        "leg 1 (A -> B): this leg flies Code zero, which is not in the boat's inventory",
    )
