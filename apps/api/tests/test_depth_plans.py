"""Baseline and alternate depth plans (SCRUM-1419).

T3 of the marks-and-waypoints redesign: the baseline uses known-depth water only and is shown by
default; the alternate may cross unknown depth, with the owner's message and the warning flag;
unknown depth is a route-check warning row, never a blocker.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.evaluate import Conditions, DepthPlans, Gap, Plan, PlannedLeg, evaluate
from app.main import create_app
from app.planning import _chords_touch_unknown, _routed_depth_plans, _walked_depth_plans
from app.polars import PolarTable
from app.routing import HeldField, route
from tests.boat_helpers import boat_type_id
from tests.support import upload_generic_polar

START_AT = datetime(2026, 11, 7, 16, 0, tzinfo=UTC)
MARKS = [("Start", 48.0, -122.0), ("Finish", 48.0, -121.99)]
FLAT = PolarTable.from_points(
    (twa, tws, 6.0) for twa in (45.0, 90.0, 135.0, 180.0) for tws in (5.0, 10.0, 20.0)
)
CALM = Conditions(wind_from_deg=0.0, wind_knots=10.0, current_set_deg=90.0, current_drift_knots=0.0)


@dataclass(frozen=True)
class FlatDepth:
    """A depth grid for the tests: covered or not, and a depth or no recorded depth."""

    covered: bool = True
    depth: float | None = 10.0
    source: str = "a depth grid for the tests"
    retrieved_at: datetime = START_AT
    required_m: float = 5.0
    draft_m: float = 2.0

    def covers(self, latitude: float, longitude: float) -> bool:
        return self.covered

    def shallow(self, latitude: float, longitude: float) -> float | None:
        return self.depth


def _plan(seconds: float) -> Plan:
    end = START_AT + timedelta(seconds=seconds)
    leg = PlannedLeg(
        index=1,
        from_waypoint="WP01",
        to_waypoint="WP02",
        from_mark="Start",
        to_mark="Finish",
        bearing_deg=0.0,
        distance_nm=1.0,
        twa_deg=90.0,
        tws_knots=10.0,
        wind_from_deg=0.0,
        current_set_deg=90.0,
        current_drift_knots=0.0,
        boat_speed_knots=6.0,
        ground_speed_knots=6.0,
        sail="Main",
        outside_range=False,
        started_at=START_AT,
        arrived_at=end,
    )
    return Plan(
        course_kind="verified",
        legs=(leg,),
        distance_nm=1.0,
        duration_seconds=seconds,
        arrived_at=end,
        warnings=(),
    )


def test_the_baseline_is_shown_by_default_and_needs_no_alternate_solve() -> None:
    calls: list[bool] = []

    def solve(strict: bool) -> Plan:
        calls.append(strict)
        return _plan(3600.0)

    plan, depth_plans = _routed_depth_plans(MARKS, solve, FlatDepth())

    assert calls == [True]
    assert plan.duration_seconds == 3600.0
    assert depth_plans.shown == "baseline"
    assert depth_plans.baseline is not None
    assert depth_plans.baseline.elapsed_seconds == 3600.0
    assert depth_plans.baseline.warning is False
    assert depth_plans.baseline.message is None
    assert depth_plans.alternate is None


def test_a_faster_alternate_is_kept_with_the_message_and_the_warning() -> None:
    calls: list[bool] = []

    def solve(strict: bool) -> Plan:
        calls.append(strict)
        return _plan(3600.0 if strict else 3000.0)

    plan, depth_plans = _routed_depth_plans(MARKS, solve, FlatDepth(depth=None))

    assert calls == [True, False]
    assert plan.duration_seconds == 3600.0
    assert depth_plans.shown == "baseline"
    alternate = depth_plans.alternate
    assert alternate is not None
    assert alternate.elapsed_seconds == 3000.0
    assert alternate.warning is True
    assert alternate.message == (
        "The course could be finished 00:10 sooner, but the track touches areas not covered by "
        "existing reference data."
    )


def test_an_alternate_that_is_not_a_minute_faster_is_dropped() -> None:
    def solve(strict: bool) -> Plan:
        return _plan(3600.0 if strict else 3570.0)

    _plan_shown, depth_plans = _routed_depth_plans(MARKS, solve, FlatDepth(covered=False))

    assert depth_plans.shown == "baseline"
    assert depth_plans.alternate is None


def test_when_the_baseline_fails_the_alternate_is_the_only_plan_shown_with_the_warning() -> None:
    def solve(strict: bool) -> Plan:
        if strict:
            raise ValueError("the frontier did not reach 'Finish'")
        return _plan(3000.0)

    plan, depth_plans = _routed_depth_plans(MARKS, solve, FlatDepth(covered=False))

    assert plan.duration_seconds == 3000.0
    assert depth_plans.shown == "alternate"
    assert depth_plans.baseline is None
    alternate = depth_plans.alternate
    assert alternate is not None
    assert alternate.warning is True
    assert alternate.message is None


def test_when_neither_plan_exists_the_baseline_refusal_is_raised() -> None:
    calls: list[bool] = []

    def solve(strict: bool) -> Plan:
        calls.append(strict)
        raise ValueError("the frontier did not reach 'Finish'")

    with pytest.raises(ValueError, match="frontier did not reach"):
        _routed_depth_plans(MARKS, solve, FlatDepth(covered=False))

    assert calls == [True, False]


def test_an_alternate_solve_that_fails_leaves_the_baseline_alone() -> None:
    def solve(strict: bool) -> Plan:
        if not strict:
            raise ValueError("the alternate search hit its cap")
        return _plan(3600.0)

    _plan_shown, depth_plans = _routed_depth_plans(MARKS, solve, FlatDepth(covered=False))

    assert depth_plans.shown == "baseline"
    assert depth_plans.alternate is None


def test_no_alternate_solve_without_a_depth_grid() -> None:
    calls: list[bool] = []

    def solve(strict: bool) -> Plan:
        calls.append(strict)
        return _plan(3600.0)

    _plan_shown, depth_plans = _routed_depth_plans(MARKS, solve, None)

    assert calls == [True]
    assert depth_plans.alternate is None


def test_a_straight_leg_touches_unknown_depth_outside_or_within_a_box() -> None:
    assert _chords_touch_unknown(MARKS, FlatDepth()) is False
    assert _chords_touch_unknown(MARKS, FlatDepth(covered=False)) is True
    assert _chords_touch_unknown(MARKS, FlatDepth(depth=None)) is True


def _walked_plan(seconds: float, *, gap: bool) -> Plan:
    plan = _plan(seconds)
    if not gap:
        return plan
    return replace(plan, gaps=(Gap(1, "WP01", "WP02", "no recorded depth"),))


def test_a_walked_plan_with_no_gap_shows_the_baseline() -> None:
    calls: list[bool] = []

    def solve(strict: bool) -> Plan:
        calls.append(strict)
        return _walked_plan(3600.0, gap=False)

    _plan_shown, depth_plans = _walked_depth_plans(MARKS, solve, FlatDepth())

    assert calls == [True]
    assert depth_plans.shown == "baseline"
    assert depth_plans.baseline is not None
    assert depth_plans.alternate is None


def test_a_walked_gap_from_unknown_depth_only_shows_the_alternate_with_warning() -> None:
    def solve(strict: bool) -> Plan:
        return _walked_plan(3600.0, gap=strict)

    plan, depth_plans = _walked_depth_plans(MARKS, solve, FlatDepth(depth=None))

    assert plan.gaps == ()
    assert depth_plans.shown == "alternate"
    assert depth_plans.baseline is None
    alternate = depth_plans.alternate
    assert alternate is not None
    assert alternate.warning is True
    assert alternate.message is None


def test_a_walked_gap_that_stays_in_both_plans_has_no_depth_plans() -> None:
    def solve(strict: bool) -> Plan:
        return _walked_plan(3600.0, gap=True)

    _plan_shown, depth_plans = _walked_depth_plans(MARKS, solve, FlatDepth())

    assert depth_plans == DepthPlans()


def test_a_walked_plan_with_no_depth_grid_has_no_depth_plans() -> None:
    def solve(strict: bool) -> Plan:
        return _walked_plan(3600.0, gap=True)

    _plan_shown, depth_plans = _walked_depth_plans(MARKS, solve, None)

    assert depth_plans == DepthPlans()


def test_a_walked_plan_with_no_legs_has_no_depth_plans() -> None:
    def solve(strict: bool) -> Plan:
        return replace(_plan(0.0), legs=())

    _plan_shown, depth_plans = _walked_depth_plans(MARKS, solve, FlatDepth())

    assert depth_plans == DepthPlans()


def test_a_walked_plan_refuses_unknown_depth_in_the_baseline_only() -> None:
    strict = evaluate(
        MARKS, FLAT, CALM, starts_at=START_AT, depth=FlatDepth(covered=False), strict_depth=True
    )
    assert strict.gaps
    assert "the depth recording has no data" in strict.gaps[0].reason
    assert (
        evaluate(MARKS, FLAT, CALM, starts_at=START_AT, depth=FlatDepth(covered=False)).gaps == ()
    )

    no_area = evaluate(
        MARKS, FLAT, CALM, starts_at=START_AT, depth=FlatDepth(depth=None), strict_depth=True
    )
    assert "the depth recording has no data" in no_area.gaps[0].reason


def test_a_routed_search_refuses_unknown_depth_when_strict() -> None:
    with pytest.raises(ValueError, match="did not reach"):
        route(
            MARKS[0],
            MARKS[1],
            FLAT,
            HeldField(CALM),
            starts_at=START_AT,
            depth=FlatDepth(covered=False),
            strict_depth=True,
        )

    result = route(
        MARKS[0],
        MARKS[1],
        FLAT,
        HeldField(CALM),
        starts_at=START_AT,
        depth=FlatDepth(covered=False),
    )
    assert result.duration_seconds > 0


@pytest.fixture
def client() -> Iterator[TestClient]:
    application = create_app(Settings(environment="test"), url="sqlite:///:memory:")
    with TestClient(application) as client:
        yield client
    application.state.session_factory.kw["bind"].dispose()


def test_a_routed_plan_over_unknown_depth_shows_the_alternate_only(client: TestClient) -> None:
    """No baseline exists over water outside the recording: the alternate is shown, with warning."""
    boat = client.post(
        "/v1/boats",
        json={
            "name": "Margaret II",
            "boat_type_id": boat_type_id(
                client, dims={"loa_m": 12.0, "beam_m": 3.6, "draft_m": 2.1}
            ),
        },
    ).json()
    event = client.post(
        "/v1/events",
        json={
            "name": "Round the County 2026",
            "starts_on": "2026-11-07",
            "time_zone": "America/Los_Angeles",
            "legs": [{"number": 1, "name": "Day one"}],
        },
    ).json()
    leg = event["legs"][0]
    course = client.post(
        f"/v1/legs/{leg['id']}/courses",
        json={
            "kind": "verified",
            "marks": [
                {"name": "Start", "latitude": 48.3, "longitude": -123.05, "position": 0},
                {"name": "Finish", "latitude": 48.35, "longitude": -123.0, "position": 1},
            ],
        },
    ).json()
    polars = upload_generic_polar(client, boat["id"])
    body: dict[str, Any] = {
        "course_id": course["id"],
        "boat_id": boat["id"],
        "polar_set_id": polars["id"],
        "starts_at": "2026-11-07T10:00:00Z",
        "conditions": {
            "wind_from_deg": 124.0,
            "wind_knots": 12.0,
            "current_set_deg": 15.0,
            "current_drift_knots": 0.5,
        },
        "route": True,
        "step_seconds": 120.0,
    }
    response = client.post(f"/v1/legs/{leg['id']}/plans", json=body)

    assert response.status_code == 200, response.text
    plan = response.json()
    depth_plans = plan["depth_plans"]
    assert depth_plans["shown"] == "alternate"
    assert depth_plans["baseline"] is None
    alternate = depth_plans["alternate"]
    assert alternate["warning"] is True
    assert alternate["message"] is None
    assert alternate["elapsed_seconds"] == plan["duration_seconds"]
