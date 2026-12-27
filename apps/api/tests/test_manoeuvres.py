"""Tacks and gybes on a routed leg (SCRUM-1124).

The rule is the router penalty's rule (SCRUM-1207): a turn that crosses the wind's axis through the
bow is a tack, one that crosses dead downwind is a gybe, and a turn on one side of the wind is not
a manoeuvre. The finder reads only the heading and the true wind angle each point carries, so an
old plan without them gets no mark.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from app.evaluate import TrackPoint
from app.manoeuvres import find_manoeuvres

START = datetime(2026, 11, 7, 16, 0, tzinfo=UTC)


def point(heading: float | None, twa: float | None, minute: int = 0) -> TrackPoint:
    """One track point at 48°N, carrying the heading and TWA handed over."""
    return TrackPoint(
        latitude=48.0 + minute * 0.01,
        longitude=-122.0,
        arrived_at=START + timedelta(minutes=minute),
        heading_deg=heading,
        twa_deg=twa,
    )


def test_a_turn_through_the_bow_is_a_tack() -> None:
    # Wind from the north: heading 30° is on the starboard side, heading 330° is on the port side.
    found = find_manoeuvres([point(30.0, 30.0, 0), point(330.0, 30.0, 10)])

    assert len(found) == 1
    assert found[0].kind == "tack"
    # The mark sits at the point the turn arrives at, where the new heading begins.
    assert found[0].latitude == 48.1
    assert found[0].longitude == -122.0
    assert found[0].arrived_at == START + timedelta(minutes=10)


def test_a_turn_through_dead_downwind_is_a_gybe() -> None:
    # Wind from the north: heading 170° is 170° off the wind, heading 190° is the other side.
    found = find_manoeuvres([point(170.0, 170.0, 0), point(190.0, 170.0, 5)])

    assert [mark.kind for mark in found] == ["gybe"]


def test_a_turn_on_one_side_of_the_wind_is_not_a_manoeuvre() -> None:
    # Heading 40° to 70° with the wind from the north: TWA grows from 40° to 70° on one side.
    assert find_manoeuvres([point(40.0, 40.0, 0), point(70.0, 70.0, 5)]) == []


def test_a_straight_run_is_not_a_manoeuvre() -> None:
    assert find_manoeuvres([point(45.0, 45.0, 0), point(45.0, 45.0, 5)]) == []


def test_a_plan_without_headings_carries_no_marks() -> None:
    old = [
        TrackPoint(48.0, -122.0, START),
        TrackPoint(48.05, -122.0, START + timedelta(minutes=10)),
    ]

    assert find_manoeuvres(old) == []


def test_a_point_with_no_twa_is_not_judged() -> None:
    assert find_manoeuvres([point(30.0, None, 0), point(330.0, 30.0, 5)]) == []
    assert find_manoeuvres([point(None, 30.0, 0), point(330.0, 30.0, 5)]) == []


def test_a_small_wind_shift_does_not_hide_a_tack() -> None:
    # The TWA drifts one degree between the points; the turn is still through the bow.
    found = find_manoeuvres([point(30.0, 30.0, 0), point(330.0, 31.0, 5)])

    assert [mark.kind for mark in found] == ["tack"]


def test_a_leg_can_make_both_marks_in_order() -> None:
    points = [
        point(30.0, 30.0, 0),
        point(330.0, 30.0, 5),  # tack through the bow
        point(190.0, 170.0, 10),
        point(170.0, 170.0, 15),  # gybe through dead downwind
    ]

    assert [mark.kind for mark in find_manoeuvres(points)] == ["tack", "gybe"]


def test_one_point_or_none_has_no_marks() -> None:
    assert find_manoeuvres([]) == []
    assert find_manoeuvres([point(30.0, 30.0, 0)]) == []
