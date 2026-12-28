"""The plan contract for course marks and waypoints (SCRUM-1420).

T1 of the marks-and-waypoints redesign: a mark keeps its role, a plan or route request carries
hard waypoints, and the plan response, saved plan and run carry the waypoints and depth plans.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from app.config import Settings
from app.evaluate import (
    DepthPlan,
    DepthPlans,
    Plan,
    PlannedLeg,
    TrackPoint,
    Waypoint,
)
from app.main import create_app
from app.models import SavedPlan
from app.plan_schemas import SavedPlanDocument
from app.stored import plan_document, plan_from_document
from app.upgrade import add_mark_role
from tests.boat_helpers import boat_type_id
from tests.support import upload_generic_polar


@pytest.fixture
def client() -> Iterator[TestClient]:
    application = create_app(Settings(environment="test"), url="sqlite:///:memory:")
    with TestClient(application) as client:
        yield client
    application.state.session_factory.kw["bind"].dispose()


def _rig(client: TestClient) -> dict[str, Any]:
    """A leg, a boat with the generic polar, and a verified two-mark course on it."""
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
                {
                    "name": "Peapod Rocks",
                    "latitude": 48.35,
                    "longitude": -123.0,
                    "rounding": "starboard",
                    "position": 1,
                },
            ],
        },
    ).json()
    polars = upload_generic_polar(client, boat["id"])
    return {"boat": boat, "event": event, "leg": leg, "course": course, "polars": polars}


def _body(rig: dict[str, Any]) -> dict[str, Any]:
    """A clean plan: wind 90° off a 34° leg, inside the generic polar's table."""
    return {
        "course_id": rig["course"]["id"],
        "boat_id": rig["boat"]["id"],
        "polar_set_id": rig["polars"]["id"],
        "starts_at": "2026-11-07T10:00:00Z",
        "conditions": {
            "wind_from_deg": 124.0,
            "wind_knots": 12.0,
            "current_set_deg": 15.0,
            "current_drift_knots": 0.5,
        },
    }


def _save(client: TestClient, rig: dict[str, Any], name: str = "Saturday") -> dict[str, Any]:
    response = client.post(
        f"/v1/legs/{rig['leg']['id']}/plans/saved",
        json={"name": name, "request": _body(rig)},
    )
    assert response.status_code == 201, response.text
    return dict(response.json())


def test_a_mark_keeps_its_role_and_only_a_round_mark_has_a_side(client: TestClient) -> None:
    leg_id = _rig(client)["leg"]["id"]
    response = client.post(
        f"/v1/legs/{leg_id}/courses",
        json={
            "kind": "verified",
            "marks": [
                {
                    "name": "Start",
                    "latitude": 48.3,
                    "longitude": -123.05,
                    "role": "start",
                    "rounding": "none",
                    "position": 0,
                },
                {
                    "name": "Peapod Rocks",
                    "latitude": 48.35,
                    "longitude": -123.0,
                    "rounding": "starboard",
                    "role": "round",
                    "position": 1,
                },
                {
                    "name": "Log line",
                    "latitude": 48.33,
                    "longitude": -123.02,
                    "role": "log",
                    "position": 2,
                },
                {
                    "name": "Finish",
                    "latitude": 48.32,
                    "longitude": -123.04,
                    "role": "finish",
                    "position": 3,
                },
            ],
        },
    )
    assert response.status_code == 201, response.text
    marks = response.json()["marks"]
    assert [mark["role"] for mark in marks] == ["start", "round", "log", "finish"]
    assert marks[0]["rounding"] is None
    assert marks[1]["rounding"] == "starboard"

    refused = client.post(
        f"/v1/legs/{leg_id}/courses",
        json={
            "kind": "verified",
            "marks": [
                {
                    "name": "Start",
                    "latitude": 48.3,
                    "longitude": -123.05,
                    "role": "start",
                    "rounding": "port",
                    "position": 0,
                },
                {"name": "Finish", "latitude": 48.35, "longitude": -123.0, "position": 1},
            ],
        },
    )
    assert refused.status_code == 422
    assert "not rounded" in refused.text


def test_a_plan_carries_waypoints_and_the_baseline_depth_plan(client: TestClient) -> None:
    rig = _rig(client)
    response = client.post(f"/v1/legs/{rig['leg']['id']}/plans", json=_body(rig))

    assert response.status_code == 200, response.text
    plan = response.json()
    # T2 (SCRUM-1418): the first waypoint is the start, behind the start line.
    assert [waypoint["kind"] for waypoint in plan["waypoints"]] == ["start"]
    assert plan["waypoints"][0]["id"] == "WP01"
    # T3 (SCRUM-1419): this stretch of water is outside the depth recording, so the baseline
    # (known-depth water only) does not exist; the alternate is the only plan shown, with warning.
    depth_plans = plan["depth_plans"]
    assert depth_plans["shown"] == "alternate"
    assert depth_plans["baseline"] is None
    alternate = depth_plans["alternate"]
    assert alternate["elapsed_seconds"] == plan["duration_seconds"]
    assert alternate["message"] is None
    assert alternate["warning"] is True
    # The walked track joins the two marks, with the times the legs start and arrive.
    assert len(alternate["track"]) == 2
    assert alternate["track"][0]["latitude"] == 48.3
    assert alternate["track"][-1]["longitude"] == -123.0


def test_hard_waypoints_travel_in_the_request_and_must_have_unique_ids(
    client: TestClient,
) -> None:
    rig = _rig(client)
    waypoints = [{"id": "U1", "latitude": 48.32, "longitude": -123.03}]
    body = {**_body(rig), "hard_waypoints": waypoints}

    planned = client.post(f"/v1/legs/{rig['leg']['id']}/plans", json=body)
    assert planned.status_code == 200, planned.text

    saved = client.post(
        f"/v1/legs/{rig['leg']['id']}/plans/saved",
        json={"name": "Through U1", "request": body},
    )
    assert saved.status_code == 201, saved.text
    assert saved.json()["inputs"]["request"]["hard_waypoints"] == waypoints

    duplicate = {
        **_body(rig),
        "hard_waypoints": [
            {"id": "U1", "latitude": 48.32, "longitude": -123.03},
            {"id": "U1", "latitude": 48.33, "longitude": -123.02},
        ],
    }
    refused = client.post(f"/v1/legs/{rig['leg']['id']}/plans", json=duplicate)
    assert refused.status_code == 422
    assert "appears more than once" in refused.text


def test_a_saved_plan_keeps_waypoints_and_depth_plans_and_an_older_one_asks_for_a_replan(
    client: TestClient,
) -> None:
    rig = _rig(client)
    computed = client.post(f"/v1/legs/{rig['leg']['id']}/plans", json=_body(rig)).json()

    saved = _save(client, rig)

    assert saved["inputs"]["planning_model_version"] == 3
    assert saved["plan"]["waypoints"] == computed["waypoints"]
    assert [waypoint["kind"] for waypoint in computed["waypoints"]] == ["start"]
    assert saved["plan"]["depth_plans"] == computed["depth_plans"]
    assert (
        saved["plan"]["depth_plans"]["alternate"]["elapsed_seconds"]
        == (computed["duration_seconds"])
    )
    assert client.get(f"/v1/saved-plans/{saved['id']}").json()["model_note"] is None

    # Rewrite the row as a version-2 plan saved before SCRUM-1420.
    with client.app.state.session_factory() as session:  # type: ignore[attr-defined]
        row = session.get(SavedPlan, saved["id"])
        assert row is not None
        row.inputs = {**row.inputs, "planning_model_version": 2}
        row.plan = {
            key: value
            for key, value in row.plan.items()
            if key
            not in (
                "waypoints",
                "depth_plans",
            )
        }
        session.commit()

    older = client.get(f"/v1/saved-plans/{saved['id']}").json()
    assert older["model_note"] is not None
    assert "course marks and waypoints" in older["model_note"]
    assert "baseline and alternate depth plans" in older["model_note"]
    assert older["plan"]["waypoints"] == []
    assert older["plan"]["depth_plans"] == {"baseline": None, "alternate": None, "shown": None}


def test_a_route_run_stores_waypoints_and_depth_plans_and_the_hard_waypoints(
    client: TestClient,
) -> None:
    rig = _rig(client)
    course = client.post(
        f"/v1/legs/{rig['leg']['id']}/courses",
        json={
            "kind": "verified",
            "marks": [
                {"name": "Start", "latitude": 47.6, "longitude": -122.45, "position": 0},
                {"name": "Finish", "latitude": 47.6, "longitude": -122.42, "position": 1},
            ],
        },
    ).json()
    waypoints = [{"id": "U1", "latitude": 47.6, "longitude": -122.43}]
    payload = {
        "course_id": course["id"],
        "boat_id": rig["boat"]["id"],
        "polar_set_id": rig["polars"]["id"],
        "starts_at": "2026-11-07T16:00:00Z",
        "conditions": {
            "wind_from_deg": 0.0,
            "wind_knots": 10.0,
            "current_set_deg": 90.0,
            "current_drift_knots": 0.0,
        },
        "step_seconds": 120.0,
        "heading_step_deg": 15.0,
        "max_turn_deg": 60.0,
        "cell_nm": 0.1,
        "max_steps": 200,
        "hard_waypoints": waypoints,
    }
    response = client.post(f"/v1/legs/{rig['leg']['id']}/routes", json=payload)

    assert response.status_code == 201, response.text
    route = response.json()["route"]
    run = client.get(f"/v1/runs/{response.json()['run_id']}").json()
    pins = run["pins"]["route"]
    assert pins["inputs"]["hard_waypoints"] == waypoints
    assert [waypoint["kind"] for waypoint in pins["waypoints"]] == ["start", "user"]
    assert pins["waypoints"][1]["id"] == "U1"
    assert pins["waypoints"][1]["user_moved"] is True
    depth_plans = pins["depth_plans"]
    assert depth_plans["shown"] == "baseline"
    assert depth_plans["alternate"] is None
    assert depth_plans["baseline"]["elapsed_seconds"] == route["duration_seconds"]
    assert len(depth_plans["baseline"]["track"]) == sum(len(leg["points"]) for leg in pins["legs"])


def test_the_route_check_input_carries_the_plans_waypoints(client: TestClient) -> None:
    rig = _rig(client)
    body = {
        "course_id": rig["course"]["id"],
        "positions": [
            {"latitude": 48.32, "longitude": -123.03},
            {"latitude": 48.33, "longitude": -123.02},
        ],
        "waypoints": [
            {
                "id": "WP01",
                "latitude": 48.3,
                "longitude": -123.05,
                "kind": "start",
                "order": 0,
                "user_moved": False,
            },
            {
                "id": "U1",
                "latitude": 48.32,
                "longitude": -123.03,
                "kind": "user",
                "order": 1,
                "user_moved": True,
            },
        ],
    }
    response = client.post(f"/v1/legs/{rig['leg']['id']}/validation", json=body)
    assert response.status_code == 200, response.text

    bad = {**body, "waypoints": [{**body["waypoints"][0], "kind": "roundabout"}]}
    refused = client.post(f"/v1/legs/{rig['leg']['id']}/validation", json=bad)
    assert refused.status_code == 422


def test_a_plan_document_round_trips_waypoints_and_depth_plans() -> None:
    start = datetime(2026, 11, 7, 10, 0, tzinfo=UTC)
    end = datetime(2026, 11, 7, 11, 0, tzinfo=UTC)
    leg = PlannedLeg(
        index=1,
        from_waypoint="WP01",
        to_waypoint="WP02",
        from_mark="Start",
        to_mark="Finish",
        bearing_deg=34.0,
        distance_nm=6.2,
        twa_deg=90.0,
        tws_knots=12.0,
        wind_from_deg=124.0,
        current_set_deg=15.0,
        current_drift_knots=0.5,
        boat_speed_knots=6.4,
        ground_speed_knots=6.1,
        sail="Genoa 2",
        outside_range=False,
        started_at=start,
        arrived_at=end,
        points=(
            TrackPoint(48.3, -123.05, start),
            TrackPoint(48.35, -123.0, end),
        ),
    )
    track = (
        TrackPoint(48.3, -123.05, start),
        TrackPoint(48.35, -123.0, end),
    )
    plan = Plan(
        course_kind="verified",
        legs=(leg,),
        distance_nm=6.2,
        duration_seconds=3600.0,
        arrived_at=end,
        warnings=(),
        waypoints=(
            Waypoint("WP01", 48.3, -123.05, "start", 0),
            Waypoint("U1", 48.32, -123.03, "user", 1, True),
        ),
        depth_plans=DepthPlans(
            baseline=DepthPlan(3600.0, track=track),
            alternate=DepthPlan(
                3000.0,
                track=track,
                message="The course could be finished 00:10 sooner.",
                warning=True,
            ),
            shown="baseline",
        ),
    )

    document = plan_document(plan)

    assert plan_from_document(document) == plan
    validated = SavedPlanDocument.model_validate(document)
    assert validated.waypoints[1].id == "U1"
    assert validated.waypoints[1].kind == "user"
    assert validated.waypoints[1].user_moved is True
    assert validated.depth_plans.shown == "baseline"
    assert validated.depth_plans.alternate is not None
    assert validated.depth_plans.alternate.warning is True
    assert len(validated.depth_plans.alternate.track) == 2

    # A plan saved before SCRUM-1420 holds neither key: it reads back with no waypoints and no
    # depth plans rather than a refusal.
    document.pop("waypoints")
    document.pop("depth_plans")
    older = plan_from_document(document)
    assert older.waypoints == ()
    assert older.depth_plans == DepthPlans()


def test_an_old_store_gains_the_mark_role_column() -> None:
    assert add_mark_role(create_engine("sqlite://")) == []
    engine = create_engine("sqlite://")
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE marks (id INTEGER PRIMARY KEY, name VARCHAR(120))"))

    assert add_mark_role(engine) == ["marks.role"]
    assert add_mark_role(engine) == []
    engine.dispose()
