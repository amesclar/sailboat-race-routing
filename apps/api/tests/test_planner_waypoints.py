"""Planner core for marks as constraints and waypoints (SCRUM-1418).

T2 of the marks-and-waypoints redesign: the plan's waypoints are the start behind the line, tacks,
gybes, sail changes and the user's hard waypoints; a hard waypoint is a point the plan passes.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from app.evaluate import DEFAULT_RULES, Conditions, SailRule, evaluate
from app.geo import distance_nm
from app.plan_waypoints import (
    START_BEHIND_NM,
    HardWaypoint,
    assign_hard_waypoints,
    behind_start,
    build_waypoints,
    expand_marks,
)
from app.polars import PolarTable
from app.routing import HeldField, SeriesField, route_course
from app.weather import CurrentSample, WindSample, conditions_series

START_AT = datetime(2026, 11, 7, 16, 0, tzinfo=UTC)
START = ("Start", 48.0, -122.0)
MIDDLE = ("Middle", 48.0, -121.975)
FINISH = ("Finish", 48.0, -121.95)
NORTH = ("Finish", 48.02, -122.0)

FLAT = PolarTable.from_points(
    (twa, tws, 6.0) for twa in (45.0, 90.0, 135.0, 180.0) for tws in (5.0, 10.0, 20.0)
)
# A hull slow on the wind's axis and fast off it, so going upwind needs tacks and going downwind
# needs gybes.
TACKING = PolarTable.from_points(
    (twa, tws, speed)
    for twa, speed in ((0.0, 1.0), (45.0, 6.0), (90.0, 6.5), (135.0, 7.0), (180.0, 2.0))
    for tws in (5.0, 10.0, 20.0)
)
CALM = Conditions(wind_from_deg=0.0, wind_knots=10.0, current_set_deg=90.0, current_drift_knots=0.0)
REACH_AND_BEAT = (
    SailRule("Jib", 0.0, 59.0, 0.0, 30.0, 0.6),
    SailRule("Kite", 59.0, 180.0, 0.0, 30.0, 1.3),
)


def _wind_turning() -> SeriesField:
    """A series whose wind turns from north to east in ten minutes: the sail changes."""
    series = conditions_series(
        [
            WindSample(at=START_AT, from_deg=0.0, knots=10.0),
            WindSample(at=START_AT + timedelta(minutes=10), from_deg=90.0, knots=10.0),
        ],
        [
            CurrentSample(at=START_AT, set_deg=90.0, drift_knots=0.0),
            CurrentSample(at=START_AT + timedelta(minutes=10), set_deg=90.0, drift_knots=0.0),
        ],
    )
    return SeriesField(series)


def test_the_first_waypoint_is_the_start_behind_the_start_line() -> None:
    plan = route_course(
        [START, MIDDLE, FINISH], FLAT, HeldField(CALM), DEFAULT_RULES, starts_at=START_AT
    ).plan
    first = plan.waypoints[0]

    assert first.kind == "start"
    assert first.id == "WP01"
    assert first.order == 0
    assert first.user_moved is False
    distance = distance_nm((first.latitude, first.longitude), (START[1], START[2]))
    assert distance == pytest.approx(START_BEHIND_NM, abs=1e-3)
    # Behind the line is away from the course: west of the start mark when the first leg runs east.
    assert first.longitude < START[2]
    assert [waypoint.order for waypoint in plan.waypoints] == list(range(len(plan.waypoints)))
    assert len({waypoint.id for waypoint in plan.waypoints}) == len(plan.waypoints)


def test_marks_are_constraints_and_not_waypoints() -> None:
    plan = route_course(
        [START, MIDDLE, FINISH], FLAT, HeldField(CALM), DEFAULT_RULES, starts_at=START_AT
    ).plan

    positions = {(waypoint.latitude, waypoint.longitude) for waypoint in plan.waypoints}
    for name, latitude, longitude in (START, MIDDLE, FINISH):
        assert (latitude, longitude) not in positions, name
    assert {waypoint.kind for waypoint in plan.waypoints} == {"start"}
    assert [leg.to_mark for leg in plan.legs] == ["Middle", "Finish"]


def test_mark_frames_are_mnn_and_waypoint_ids_are_wpnn() -> None:
    """Marks read Mnn in course order and waypoints WPnn in track order; finish stays a mark."""
    plan = route_course(
        [START, MIDDLE, FINISH], FLAT, HeldField(CALM), DEFAULT_RULES, starts_at=START_AT
    ).plan

    marks = [plan.legs[0].from_waypoint, *(leg.to_waypoint for leg in plan.legs)]
    assert marks == ["M01", "M02", "M03"]
    assert plan.legs[-1].to_mark == "Finish"
    ids = {waypoint.id for waypoint in plan.waypoints}
    assert ids == {"WP01"}
    assert not ids & set(marks)
    assert all(label.startswith("M") for label in marks)


@pytest.mark.parametrize(
    ("wind_from", "kind"),
    [(0.0, "tack"), (180.0, "gybe")],
)
def test_a_tack_and_a_gybe_are_waypoints_on_the_track(wind_from: float, kind: str) -> None:
    conditions = Conditions(
        wind_from_deg=wind_from, wind_knots=10.0, current_set_deg=90.0, current_drift_knots=0.0
    )
    plan = route_course(
        [START, NORTH], TACKING, HeldField(conditions), DEFAULT_RULES, starts_at=START_AT
    ).plan

    kinds = [waypoint.kind for waypoint in plan.waypoints]
    assert kind in kinds
    assert kinds[0] == "start"
    track = {(point.latitude, point.longitude) for point in plan.legs[0].points}
    for waypoint in plan.waypoints:
        if waypoint.kind == kind:
            assert (waypoint.latitude, waypoint.longitude) in track


def test_a_sail_change_is_a_waypoint_and_a_leg_sail_change() -> None:
    plan = route_course(
        [START, FINISH],
        FLAT,
        _wind_turning(),
        REACH_AND_BEAT,
        starts_at=START_AT,
    ).plan

    changes = [waypoint for waypoint in plan.waypoints if waypoint.kind == "sail_change"]
    assert changes, plan.waypoints
    leg = plan.legs[0]
    assert [change.sail for change in leg.sail_changes] == ["Main + Jib"]
    assert (changes[0].latitude, changes[0].longitude) == pytest.approx(
        (leg.sail_changes[0].latitude, leg.sail_changes[0].longitude)
    )
    assert [waypoint.order for waypoint in plan.waypoints] == list(range(len(plan.waypoints)))


def test_hard_waypoints_are_passed_in_the_request_order_and_become_user_waypoints() -> None:
    first = HardWaypoint("U2", 48.005, -121.97)
    second = HardWaypoint("U1", 48.01, -121.96)
    plan = route_course(
        [START, FINISH],
        FLAT,
        HeldField(CALM),
        DEFAULT_RULES,
        starts_at=START_AT,
        hard_waypoints=(first, second),
    ).plan

    users = [waypoint for waypoint in plan.waypoints if waypoint.kind == "user"]
    assert [waypoint.id for waypoint in users] == ["U2", "U1"]
    assert all(waypoint.user_moved for waypoint in users)
    assert [waypoint.order for waypoint in users] == [1, 2]
    points = plan.legs[0].points
    positions = [(point.latitude, point.longitude) for point in points]
    first_at = positions.index((first.latitude, first.longitude))
    second_at = positions.index((second.latitude, second.longitude))
    assert first_at < second_at
    assert plan.legs[0].distance_nm > distance_nm((START[1], START[2]), (FINISH[1], FINISH[2]))
    assert (second.latitude, second.longitude) in set(positions)


def test_a_hard_waypoint_on_a_leg_is_assigned_to_its_nearest_leg() -> None:
    near_first = HardWaypoint("A", 48.001, -121.99)
    near_second = HardWaypoint("B", 48.001, -121.96)
    order = [HardWaypoint("C", 48.002, -121.985), HardWaypoint("D", 48.002, -121.992)]
    assigned = assign_hard_waypoints([START, MIDDLE, FINISH], [near_second, near_first, *order])

    assert [tuple(waypoint.id for waypoint in leg) for leg in assigned] == [
        ("A", "C", "D"),
        ("B",),
    ]
    assert [
        stop[0] for stop in expand_marks([START, MIDDLE, FINISH], [near_first, near_second])
    ] == [
        "Start",
        "A",
        "Middle",
        "B",
        "Finish",
    ]


def test_a_hard_waypoint_on_a_fixed_track_is_a_user_waypoint() -> None:
    waypoint = HardWaypoint("U1", 48.002, -121.985)
    plan = evaluate(
        [START, FINISH],
        FLAT,
        CALM,
        DEFAULT_RULES,
        starts_at=START_AT,
        hard_waypoints=(waypoint,),
    )

    assert [leg.to_mark for leg in plan.legs] == ["U1", "Finish"]
    assert [(item.kind, item.id, item.order, item.user_moved) for item in plan.waypoints] == [
        ("start", "WP01", 0, False),
        ("user", "U1", 1, True),
    ]
    assert plan.waypoints[1].latitude == pytest.approx(waypoint.latitude)
    assert plan.waypoints[1].longitude == pytest.approx(waypoint.longitude)
    assert plan.legs[0].arrived_at < plan.legs[1].arrived_at


def test_waypoints_are_built_in_track_order_with_unique_ids() -> None:
    events = [
        (START_AT + timedelta(seconds=60), "user", "U1", 48.001, -121.99, True),
        (START_AT + timedelta(seconds=30), "tack", None, 48.002, -121.98, False),
        (START_AT + timedelta(seconds=30), "sail_change", None, 48.002, -121.98, False),
    ]
    waypoints = build_waypoints([START, FINISH], events)

    assert [(item.id, item.kind, item.order, item.user_moved) for item in waypoints] == [
        ("WP01", "start", 0, False),
        ("WP02", "tack", 1, False),
        ("WP03", "sail_change", 2, False),
        ("U1", "user", 3, True),
    ]


def test_generated_waypoints_skip_an_id_a_user_waypoint_holds() -> None:
    """User ids are kept and generated WPnn ids skip them in track order (SCRUM-1430)."""
    events = [
        (START_AT + timedelta(seconds=10), "tack", None, 48.001, -121.99, False),
        (START_AT + timedelta(seconds=20), "user", "WP02", 48.002, -121.98, True),
        (START_AT + timedelta(seconds=30), "tack", None, 48.003, -121.97, False),
    ]
    waypoints = build_waypoints([START, FINISH], events)

    assert [(item.id, item.kind, item.order, item.user_moved) for item in waypoints] == [
        ("WP01", "start", 0, False),
        ("WP03", "tack", 1, False),
        ("WP02", "user", 2, True),
        ("WP04", "tack", 3, False),
    ]


def test_the_start_behind_two_identical_marks_stays_on_the_mark() -> None:
    same = ("Same", 48.0, -122.0)
    assert behind_start([same, same]) == pytest.approx((48.0, -122.0))


def test_the_track_ends_a_short_distance_past_a_finish_line_mark() -> None:
    """A finish mark ends the track past itself; no waypoint is added there (SCRUM-1465)."""
    plain = route_course(
        [START, FINISH], FLAT, HeldField(CALM), DEFAULT_RULES, starts_at=START_AT
    ).plan
    finish = route_course(
        [START, FINISH],
        FLAT,
        HeldField(CALM),
        DEFAULT_RULES,
        starts_at=START_AT,
        roles=("start", "finish"),
    ).plan

    assert plain.legs[-1].points[-1].longitude == pytest.approx(FINISH[2], abs=1e-6)
    last = finish.legs[-1].points[-1]
    assert last.longitude > FINISH[2]
    assert last.latitude == pytest.approx(FINISH[1], abs=1e-6)
    assert distance_nm((FINISH[1], FINISH[2]), (last.latitude, last.longitude)) == pytest.approx(
        0.05, abs=1e-3
    )
    assert [waypoint.id for waypoint in finish.waypoints] == [
        waypoint.id for waypoint in plain.waypoints
    ]


def test_roles_must_match_the_marks() -> None:
    """One role belongs to one mark, as the rounding sides do."""
    with pytest.raises(ValueError, match="roles has 1 entries for 2 marks"):
        route_course(
            [START, FINISH],
            FLAT,
            HeldField(CALM),
            DEFAULT_RULES,
            starts_at=START_AT,
            roles=("finish",),
        )


def test_a_leg_that_starts_on_a_new_sail_records_it_at_its_start_only() -> None:
    """A leg start change is one waypoint and one row at the mark; finish gets none (SCRUM-1460)."""
    conditions = Conditions(
        wind_from_deg=0.0, wind_knots=10.0, current_set_deg=90.0, current_drift_knots=0.0
    )
    plan = route_course(
        [START, MIDDLE, ("Finish", 48.02, -121.975)],
        FLAT,
        HeldField(conditions),
        REACH_AND_BEAT,
        starts_at=START_AT,
    ).plan

    assert [leg.sail for leg in plan.legs] == ["Main + Kite", "Main + Jib"]
    changes = [waypoint for waypoint in plan.waypoints if waypoint.kind == "sail_change"]
    assert [(waypoint.latitude, waypoint.longitude) for waypoint in changes] == [
        pytest.approx((MIDDLE[1], MIDDLE[2]))
    ]
    assert [waypoint.kind for waypoint in plan.waypoints] == ["start", "sail_change"]
    second = plan.legs[1]
    assert [
        (change.sail, change.distance_nm, change.from_seconds) for change in second.sail_changes
    ] == [("Main + Jib", 0.0, 0.0)]
    assert (second.sail_changes[0].latitude, second.sail_changes[0].longitude) == pytest.approx(
        (MIDDLE[1], MIDDLE[2])
    )
    # No waypoint at the finish mark, and no change row on the leg into it.
    positions = [(waypoint.latitude, waypoint.longitude) for waypoint in plan.waypoints]
    assert pytest.approx((48.02, -121.975)) not in positions
