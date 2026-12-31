"""`POST /v1/legs/{leg_id}/routes`: the route the API returns and the run it saves beside it."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.weather import ConditionsService, RecordedSource
from tests.support import upload_generic_polar

FIXTURES = Path(__file__).resolve().parents[3] / "fixtures" / "weather"

START_AT = "2026-11-07T16:00:00Z"
CONDITIONS = {
    "wind_from_deg": 0.0,
    "wind_knots": 10.0,
    "current_set_deg": 90.0,
    "current_drift_knots": 0.0,
}
# A short reach of open water in Puget Sound, so the land grid the router reads every step
# against does not decide these tests: the marks are water, and the line between them is water.
MARK_START = {"name": "Start", "latitude": 47.6, "longitude": -122.45, "position": 0}
MARK_FINISH = {"name": "Finish", "latitude": 47.6, "longitude": -122.42, "position": 1}


@pytest.fixture
def client() -> Iterator[TestClient]:
    application = create_app(Settings(environment="test"), url="sqlite:///:memory:")
    with TestClient(application) as client:
        yield client
    application.state.session_factory.kw["bind"].dispose()


@pytest.fixture
def recorded_client() -> Iterator[TestClient]:
    """A client whose conditions come from the committed San Juan recording (SCRUM-1460)."""
    application = create_app(
        Settings(environment="test"),
        url="sqlite:///:memory:",
        conditions=ConditionsService(
            RecordedSource(FIXTURES),
            clock=lambda: datetime(2026, 12, 5, 21, 30, tzinfo=UTC),
        ),
    )
    with TestClient(application) as client:
        yield client
    application.state.session_factory.kw["bind"].dispose()


def _leg(client: TestClient) -> int:
    response = client.post(
        "/v1/events",
        json={
            "name": "Southern Sound Series",
            "starts_on": "2026-11-07",
            "time_zone": "America/Los_Angeles",
            "legs": [{"number": 1, "name": "Winter Vashon"}, {"number": 2, "name": "Day two"}],
        },
    )
    assert response.status_code == 201, response.text
    return int(response.json()["legs"][0]["id"])


def _boat(client: TestClient, name: str = "Margaret II", *, hull: str = "J/120") -> dict[str, Any]:
    from tests.boat_helpers import add_boat

    response = type(
        "R",
        (),
        {
            "status_code": 201,
            "json": lambda self: add_boat(client, name, hull, dims={"loa_m": 12.0}),
        },
    )()
    assert response.status_code == 201, response.text
    return dict(response.json())


def _polars(client: TestClient, boat_id: int) -> dict[str, Any]:
    response = client.post(
        f"/v1/boats/{boat_id}/polar-sets",
        json={
            "name": "ORC certificate",
            "source": "ORC 2026 certificate PDF",
            "confidence": "measured",
            "points": [
                {"twa_deg": 45.0, "tws_knots": 10.0, "speed_knots": 6.1},
                {"twa_deg": 90.0, "tws_knots": 10.0, "speed_knots": 7.4},
                {"twa_deg": 135.0, "tws_knots": 10.0, "speed_knots": 5.6},
                {"twa_deg": 180.0, "tws_knots": 10.0, "speed_knots": 4.0},
            ],
        },
    )
    assert response.status_code == 201, response.text
    return dict(response.json())


def _course(
    client: TestClient,
    leg_id: int,
    *,
    marks: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    response = client.post(
        f"/v1/legs/{leg_id}/courses",
        json={"marks": marks if marks is not None else [MARK_START, MARK_FINISH]},
    )
    assert response.status_code == 201, response.text
    return dict(response.json())


def _payload(
    *, course_id: int, boat_id: int, polars_id: int, **overrides: object
) -> dict[str, Any]:
    body: dict[str, Any] = {
        "course_id": course_id,
        "boat_id": boat_id,
        "polar_set_id": polars_id,
        "starts_at": START_AT,
        "conditions": dict(CONDITIONS),
        "step_seconds": 120.0,
        "heading_step_deg": 15.0,
        "max_turn_deg": 60.0,
        "cell_nm": 0.1,
        "max_steps": 200,
    }
    body.update(overrides)
    return body


def _route(client: TestClient, leg_id: int, payload: dict[str, Any]) -> httpx.Response:
    response = client.post(f"/v1/legs/{leg_id}/routes", json=payload)
    assert isinstance(response, httpx.Response)
    return response


def _setup(client: TestClient) -> tuple[int, dict[str, Any], dict[str, Any], dict[str, Any]]:
    leg_id = _leg(client)
    boat = _boat(client)
    polars = _polars(client, boat["id"])
    course = _course(client, leg_id)
    return leg_id, boat, polars, course


def test_a_run_pins_the_rounding_sides_that_steered_the_route(client: TestClient) -> None:
    """A stored run says which marks it obeyed, so a changed side is visibly a different run."""
    leg_id = _leg(client)
    boat = _boat(client)
    polars = _polars(client, boat["id"])
    course = _course(
        client,
        leg_id,
        marks=[
            {**MARK_START, "rounding": "none"},
            {
                "name": "Mid mark",
                "latitude": 47.62,
                "longitude": -122.45,
                "position": 1,
                "rounding": "starboard",
            },
            {
                "name": "Finish",
                "latitude": 47.62,
                "longitude": -122.42,
                "position": 2,
                "rounding": "none",
            },
        ],
    )
    response = _route(
        client,
        leg_id,
        _payload(course_id=course["id"], boat_id=boat["id"], polars_id=polars["id"]),
    )
    assert response.status_code == 201, response.text
    run = client.get(f"/v1/runs/{response.json()['run_id']}").json()

    pins = run["pins"]["route"]
    assert [(item["name"], item["side"]) for item in pins["roundings"]] == [
        ("Mid mark", "starboard")
    ]
    # The point the mark was rounded at is a few metres off it, not the mark itself.
    assert abs(pins["roundings"][0]["latitude"] - 47.62) < 0.001
    assert abs(pins["roundings"][0]["longitude"] + 122.45) < 0.001
    assert any("M02 must be left to starboard" in item for item in pins["warnings"])


def test_a_route_is_returned_and_saved_as_a_run(client: TestClient) -> None:
    """The acceptance path: a route out, and the run that pins what produced it."""
    leg_id, boat, polars, course = _setup(client)
    response = _route(
        client,
        leg_id,
        _payload(course_id=course["id"], boat_id=boat["id"], polars_id=polars["id"]),
    )
    assert response.status_code == 201, response.text
    saved = response.json()
    route = saved["route"]

    assert "course_kind" not in route
    legs = route["legs"]
    assert len(legs) == 1
    assert (legs[0]["from_waypoint"], legs[0]["to_waypoint"]) == ("M01", "M02")
    assert legs[0]["sail"]
    assert len(legs[0]["points"]) >= 2
    assert legs[0]["points"][0]["latitude"] == 47.6
    assert legs[0]["points"][-1]["longitude"] == pytest.approx(-122.42)
    assert route["duration_seconds"] > 0
    assert route["arrived_at"].endswith("Z")
    assert any("one reading held over the whole course" in warning for warning in route["warnings"])
    assert route["candidates"] >= route["steps"]

    run = client.get(f"/v1/runs/{saved['run_id']}")
    assert run.status_code == 200
    pins = run.json()["pins"]
    assert pins["boat"]["name"] == "Margaret II"
    assert pins["route"]["legs"][0]["points"][0]["index"] == 1
    assert pins["route"]["legs"][-1]["points"][-1]["index"] == len(legs[-1]["points"])
    assert [leg["sail"] for leg in pins["route"]["legs"]] == [leg["sail"] for leg in legs]
    assert pins["route"]["arrived_at"] == route["arrived_at"]
    inputs = pins["route"]["inputs"]
    assert inputs["starts_at"] == START_AT
    assert inputs["conditions"] == CONDITIONS
    assert inputs["cell_nm"] == 0.1
    assert inputs["max_steps"] == 200
    assert inputs["change_margin"] == 0.02

    document = client.get(f"/v1/runs/{saved['run_id']}/export")
    assert document.status_code == 200
    imported = client.post(f"/v1/legs/{leg_id}/runs/import", json=document.json())
    assert imported.status_code == 201, imported.text
    assert client.get(f"/v1/runs/{imported.json()['id']}").json()["pins"] == pins


def test_a_named_route_is_saved_under_its_name(client: TestClient) -> None:
    """A crew that named the run gets that name, not a generated one."""
    leg_id, boat, polars, course = _setup(client)
    response = _route(
        client,
        leg_id,
        _payload(
            course_id=course["id"],
            boat_id=boat["id"],
            polars_id=polars["id"],
            name="Saturday morning",
        ),
    )
    assert response.status_code == 201, response.text
    saved = response.json()
    assert client.get(f"/v1/runs/{saved['run_id']}").json()["name"] == "Saturday morning"


def test_a_three_mark_course_is_solved_mark_to_mark_with_a_sail_per_leg(
    client: TestClient,
) -> None:
    """The acceptance path: a leg per mark pair, arrivals in order, and the files' labels."""
    leg_id = _leg(client)
    boat = _boat(client)
    polars = _polars(client, boat["id"])
    course = _course(
        client,
        leg_id,
        marks=[
            MARK_START,
            {
                "name": "Peapod Rocks",
                "latitude": 47.6,
                "longitude": -122.435,
                "rounding": "starboard",
                "position": 1,
            },
            {**MARK_FINISH, "position": 2},
        ],
    )
    response = _route(
        client,
        leg_id,
        _payload(course_id=course["id"], boat_id=boat["id"], polars_id=polars["id"]),
    )
    assert response.status_code == 201, response.text
    route = response.json()["route"]
    legs = route["legs"]
    assert [leg["index"] for leg in legs] == [1, 2]
    assert [(leg["from_waypoint"], leg["to_waypoint"]) for leg in legs] == [
        ("M01", "M02"),
        ("M02", "M03"),
    ]
    assert all(leg["sail"] for leg in legs)
    assert legs[1]["started_at"] == legs[0]["arrived_at"]
    assert legs[0]["arrived_at"] < legs[1]["arrived_at"]
    assert route["arrived_at"] == legs[-1]["arrived_at"]
    assert not any("does not visit" in warning for warning in route["warnings"])
    assert any("re-chose it at each step" in warning for leg in legs for warning in leg["warnings"])


def test_a_fetched_series_routes_on_the_field_it_describes(client: TestClient) -> None:
    """A posted series with its provenance is walked in time and the route carries the note."""
    leg_id, boat, polars, course = _setup(client)
    response = _route(
        client,
        leg_id,
        _payload(
            course_id=course["id"],
            boat_id=boat["id"],
            polars_id=polars["id"],
            conditions_series={
                "wind": [
                    {"at": START_AT, "from_deg": 0.0, "knots": 10.0},
                    {"at": "2026-11-07T18:00:00Z", "from_deg": 0.0, "knots": 14.0},
                ],
                "current": [
                    {"at": START_AT, "set_deg": 90.0, "drift_knots": 0.0},
                    {"at": "2026-11-07T18:00:00Z", "set_deg": 90.0, "drift_knots": 0.0},
                ],
            },
            conditions_source={
                "source": "Open-Meteo HRRR",
                "mode": "forecast",
                "retrieved_at": START_AT,
                "resolution_km": 3.0,
            },
        ),
    )
    assert response.status_code == 201, response.text
    route = response.json()["route"]
    assert "forecast series" in route["field"]
    assert any(warning.startswith("conditions: Open-Meteo HRRR") for warning in route["warnings"])


def test_a_posted_series_is_pinned_hour_by_hour(client: TestClient) -> None:
    """A replay must not fetch the forecast again: the run carries the hours it read."""
    leg_id, boat, polars, course = _setup(client)
    response = _route(
        client,
        leg_id,
        _payload(
            course_id=course["id"],
            boat_id=boat["id"],
            polars_id=polars["id"],
            conditions_series={
                "wind": [
                    {"at": START_AT, "from_deg": 0.0, "knots": 10.0},
                    {"at": "2026-11-07T18:00:00Z", "from_deg": 0.0, "knots": 14.0},
                ],
                "current": [
                    {"at": START_AT, "set_deg": 90.0, "drift_knots": 0.0},
                    {"at": "2026-11-07T18:00:00Z", "set_deg": 90.0, "drift_knots": 0.0},
                ],
            },
            conditions_source={
                "source": "Open-Meteo HRRR",
                "mode": "forecast",
                "retrieved_at": START_AT,
                "resolution_km": 3.0,
            },
        ),
    )
    assert response.status_code == 201, response.text
    run = client.get(f"/v1/runs/{response.json()['run_id']}")
    inputs = run.json()["pins"]["route"]["inputs"]
    assert inputs["starts_at"] == START_AT
    assert inputs["conditions_series"]["wind"] == [
        {"at": START_AT, "from_deg": 0.0, "knots": 10.0},
        {"at": "2026-11-07T18:00:00Z", "from_deg": 0.0, "knots": 14.0},
    ]
    assert inputs["conditions_series"]["current"][1]["drift_knots"] == 0.0
    assert inputs["conditions_source"]["source"] == "Open-Meteo HRRR"
    assert inputs["conditions_source"]["retrieved_at"] == START_AT


def test_a_series_without_its_provenance_is_refused(client: TestClient) -> None:
    """The screen would mislabel it as typed, so it never reaches the router."""
    leg_id, boat, polars, course = _setup(client)
    response = _route(
        client,
        leg_id,
        _payload(
            course_id=course["id"],
            boat_id=boat["id"],
            polars_id=polars["id"],
            conditions_series={
                "wind": [{"at": START_AT, "from_deg": 0.0, "knots": 10.0}],
                "current": [{"at": START_AT, "set_deg": 90.0, "drift_knots": 0.0}],
            },
        ),
    )
    assert response.status_code == 422
    assert "conditions_series must travel with conditions_source" in response.text


def test_a_course_with_one_mark_cannot_be_routed(client: TestClient) -> None:
    """A route needs two ends; a signal course with one mark has one."""
    leg_id = _leg(client)
    boat = _boat(client)
    polars = _polars(client, boat["id"])
    course = _course(client, leg_id, marks=[MARK_START])
    response = _route(
        client,
        leg_id,
        _payload(course_id=course["id"], boat_id=boat["id"], polars_id=polars["id"]),
    )
    assert response.status_code == 422
    assert "a route needs a start and a finish" in response.text


def test_an_unknown_leg_boat_polar_set_or_course_is_a_404(client: TestClient) -> None:
    """Every identity is checked before anything is computed."""
    leg_id, boat, polars, course = _setup(client)
    payload = _payload(course_id=course["id"], boat_id=boat["id"], polars_id=polars["id"])
    assert _route(client, 999, payload).status_code == 404
    assert (
        client.post(f"/v1/legs/{leg_id}/routes", json={**payload, "boat_id": 999}).status_code
        == 404
    )
    assert (
        client.post(f"/v1/legs/{leg_id}/routes", json={**payload, "polar_set_id": 999}).status_code
        == 404
    )
    assert (
        client.post(f"/v1/legs/{leg_id}/routes", json={**payload, "course_id": 999}).status_code
        == 404
    )


def test_a_course_or_polar_set_from_another_leg_or_boat_is_a_409(client: TestClient) -> None:
    """Ownership is not implied: the other leg owns that course, the other boat that polar."""
    leg_id, boat, polars, course = _setup(client)
    other_boat = _boat(client, "Blue Heron", hull="Olson 30")
    other_polars = _polars(client, other_boat["id"])
    other_leg = int(client.get("/v1/events").json()[0]["legs"][1]["id"])
    other_course = _course(client, other_leg)

    borrowed = _route(
        client,
        leg_id,
        _payload(course_id=course["id"], boat_id=boat["id"], polars_id=other_polars["id"]),
    )
    assert borrowed.status_code == 409
    assert "is not the table of boat" in borrowed.text

    foreign = _route(
        client,
        leg_id,
        _payload(course_id=other_course["id"], boat_id=boat["id"], polars_id=polars["id"]),
    )
    assert foreign.status_code == 409
    assert "does not belong to leg" in foreign.text


def test_a_search_that_hits_its_limit_is_a_422_naming_the_limit(client: TestClient) -> None:
    """The engine's refusals reach the client as a 422 with the sentence the engine wrote."""
    leg_id, boat, polars, course = _setup(client)
    response = _route(
        client,
        leg_id,
        _payload(
            course_id=course["id"],
            boat_id=boat["id"],
            polars_id=polars["id"],
            max_steps=1,
        ),
    )
    assert response.status_code == 422
    assert "the horizon is 1 steps" in response.text

    over_budget = _route(
        client,
        leg_id,
        _payload(
            course_id=course["id"],
            boat_id=boat["id"],
            polars_id=polars["id"],
            step_seconds=3600.0,
            max_steps=10000,
        ),
    )
    assert over_budget.status_code == 422
    assert "48 h" in over_budget.text


def test_a_routed_plan_steps_far_enough_to_leave_a_grid_cell(client: TestClient) -> None:
    """The walk's 5 s default cannot move the router's grid, so the route gets a longer step.

    Without it every arrival falls in the cell before it and the frontier never moves (SCRUM-925).
    """
    leg_id, boat, polars, course = _setup(client)
    body = _payload(course_id=course["id"], boat_id=boat["id"], polars_id=polars["id"], route=True)
    body.pop("step_seconds", None)
    response = client.post(f"/v1/legs/{leg_id}/plans", json=body)
    assert response.status_code == 200, response.text
    assert len(response.json()["legs"][0]["points"]) > 2


def test_a_routed_plan_on_a_slow_leg_carries_its_line(client: TestClient) -> None:
    """A leg sailed below the polar's fastest cell needs a longer step, not a 422 (SCRUM-1080).

    Stepped at the polar's fastest cell, every arrival lands in a cell the frontier already claimed,
    so the search ends with nothing to expand.
    """
    leg_id = _leg(client)
    boat = _boat(client)
    slow = client.post(
        f"/v1/boats/{boat['id']}/polar-sets",
        json={
            "name": "Light-air table",
            "source": "invented for this test, not a measurement",
            "confidence": "generic",
            "points": [
                {"twa_deg": 45.0, "tws_knots": 20.0, "speed_knots": 10.0},
                {"twa_deg": 90.0, "tws_knots": 20.0, "speed_knots": 10.0},
                {"twa_deg": 180.0, "tws_knots": 20.0, "speed_knots": 4.0},
            ],
        },
    )
    assert slow.status_code == 201, slow.text
    course = _course(
        client,
        leg_id,
        marks=[
            {"name": "Start", "latitude": 47.6, "longitude": -122.45, "position": 0},
            {"name": "Finish", "latitude": 47.55, "longitude": -122.45, "position": 1},
        ],
    )
    body = _payload(
        course_id=course["id"],
        boat_id=boat["id"],
        polars_id=slow.json()["id"],
        route=True,
        conditions={
            "wind_from_deg": 0.0,
            "wind_knots": 20.0,
            "current_set_deg": 90.0,
            "current_drift_knots": 0.0,
        },
    )
    body.pop("step_seconds", None)
    response = client.post(f"/v1/legs/{leg_id}/plans", json=body)
    assert response.status_code == 200, response.text
    assert len(response.json()["legs"][0]["points"]) > 2


def test_a_routed_plan_carries_the_line_it_solved(client: TestClient) -> None:
    """The page draws the route, so the plan hands it the points (SCRUM-921)."""
    leg_id, boat, polars, course = _setup(client)
    body = _payload(course_id=course["id"], boat_id=boat["id"], polars_id=polars["id"], route=True)

    routed = client.post(f"/v1/legs/{leg_id}/plans", json=body)
    assert routed.status_code == 200, routed.text
    points = routed.json()["legs"][0]["points"]
    assert len(points) > 2
    assert points[0]["latitude"] == pytest.approx(MARK_START["latitude"], abs=1e-6)
    assert points[-1]["longitude"] == pytest.approx(MARK_FINISH["longitude"], abs=1e-6)
    assert all(point["arrived_at"] for point in points)
    # Every point carries the heading steered and the TWA it was sailed at (SCRUM-1124).
    assert all(point["heading_deg"] is not None for point in points)
    assert all(point["twa_deg"] is not None for point in points)
    assert routed.json()["legs"][0]["manoeuvres"] == []

    # `route: false` has no effect: the plan always routes over the water (SCRUM-1465).
    chorded = client.post(f"/v1/legs/{leg_id}/plans", json={**body, "route": False})
    assert chorded.status_code == 200, chorded.text
    assert chorded.json()["legs"][0]["points"] == points


def test_a_route_run_uses_the_boats_tack_gybe_time_and_an_override_wins(client: TestClient) -> None:
    """The effective tack/gybe time enters the route and the run keeps it (SCRUM-1207)."""
    leg_id = _leg(client)
    boat = _boat(client)
    polar = client.post(
        f"/v1/boats/{boat['id']}/polar-sets",
        json={
            "name": "Upwind table",
            "source": "invented for this test, not a measurement",
            "confidence": "generic",
            "points": [
                {"twa_deg": 0.0, "tws_knots": 10.0, "speed_knots": 0.5},
                {"twa_deg": 45.0, "tws_knots": 10.0, "speed_knots": 6.0},
                {"twa_deg": 90.0, "tws_knots": 10.0, "speed_knots": 2.0},
                {"twa_deg": 135.0, "tws_knots": 10.0, "speed_knots": 2.0},
                {"twa_deg": 180.0, "tws_knots": 10.0, "speed_knots": 0.5},
            ],
        },
    )
    assert polar.status_code == 201, polar.text
    course = _course(
        client,
        leg_id,
        marks=[
            {**MARK_START},
            {
                "name": "Finish",
                "latitude": 47.6,
                "longitude": -122.47,
                "position": 1,
            },
        ],
    )
    upwind = {
        "wind_from_deg": 270.0,
        "wind_knots": 10.0,
        "current_set_deg": 90.0,
        "current_drift_knots": 0.0,
    }
    base = _payload(
        course_id=course["id"],
        boat_id=boat["id"],
        polars_id=polar.json()["id"],
        conditions=upwind,
        step_seconds=40.0,
        heading_step_deg=45.0,
        max_turn_deg=90.0,
        cell_nm=0.05,
        max_steps=500,
    )

    plain = _route(client, leg_id, {**base, "tack_gybe_penalty_seconds": 0})
    assert plain.status_code == 201, plain.text
    charged = _route(client, leg_id, {**base, "tack_gybe_penalty_seconds": 120})
    assert charged.status_code == 201, charged.text

    plain_route = plain.json()["route"]
    charged_route = charged.json()["route"]
    assert charged_route["duration_seconds"] > plain_route["duration_seconds"]
    assert any("tack/gybe time" in warning for warning in charged_route["legs"][0]["warnings"])
    assert not any("tack/gybe time" in warning for warning in plain_route["legs"][0]["warnings"])
    run = client.get(f"/v1/runs/{charged.json()['run_id']}").json()
    assert run["pins"]["tuning"]["tack_gybe_penalty_seconds"] == 120


def test_the_routed_san_juan_plan_puts_sail_changes_at_leg_starts(
    recorded_client: TestClient,
) -> None:
    """The recorded san-juan-offshore route: start, change at South, change at East (SCRUM-1460)."""
    client = recorded_client
    event = client.post(
        "/v1/events",
        json={
            "name": "San Juan offshore",
            "starts_on": "2026-11-07",
            "time_zone": "America/Los_Angeles",
            "legs": [{"number": 1, "name": "Day one"}],
        },
    )
    assert event.status_code == 201, event.text
    leg_id = int(event.json()["legs"][0]["id"])
    boat = _boat(client)
    polar = upload_generic_polar(client, boat["id"])
    course = _course(
        client,
        leg_id,
        marks=[
            {
                "name": "Start — off South Beach",
                "latitude": 48.455,
                "longitude": -123.06,
                "role": "start",
                "position": 0,
            },
            {
                "name": "South — off Salmon Bank",
                "latitude": 48.42,
                "longitude": -123.04,
                "role": "round",
                "position": 1,
            },
            {
                "name": "East — east of Salmon Bank",
                "latitude": 48.42,
                "longitude": -122.95,
                "role": "round",
                "position": 2,
            },
            {
                "name": "Finish — San Juan Channel north",
                "latitude": 48.48,
                "longitude": -122.955,
                "role": "finish",
                "position": 3,
            },
        ],
    )
    response = client.post(
        f"/v1/legs/{leg_id}/plans",
        json={
            "course_id": course["id"],
            "boat_id": boat["id"],
            "polar_set_id": polar["id"],
            "starts_at": "2026-11-07T18:00:00Z",
            "route": True,
        },
    )
    assert response.status_code == 200, response.text
    plan = response.json()

    assert [leg["sail"] for leg in plan["legs"]] == [
        "Main + Genoa 3",
        "Main + Genoa 1",
        "Main + Genoa 2",
    ]
    waypoints = plan["waypoints"]
    kinds = [waypoint["kind"] for waypoint in waypoints]
    assert kinds[0] == "start"
    # WP01 starts behind the start line: north-west of Start, away from South (SCRUM-1460).
    assert waypoints[0]["latitude"] > 48.455 and waypoints[0]["longitude"] < -123.06
    changes = [waypoint for waypoint in waypoints if waypoint["kind"] == "sail_change"]
    assert [(waypoint["latitude"], waypoint["longitude"]) for waypoint in changes] == [
        pytest.approx((48.42, -123.04)),
        pytest.approx((48.42, -122.95)),
    ]
    # Leg 2 is a beat: the router tacks up it instead of sailing inside the polar's 52° edge
    # (SCRUM-1479). Every tack waypoint is a tack the leg records, on the leg's track.
    leg2 = plan["legs"][1]
    tacks = [waypoint for waypoint in waypoints if waypoint["kind"] == "tack"]
    assert len(tacks) == sum(1 for item in leg2["manoeuvres"] if item["kind"] == "tack") >= 1
    assert not any(waypoint["kind"] == "gybe" for waypoint in waypoints)
    leg2_track = {
        (round(point["latitude"], 6), round(point["longitude"], 6)) for point in leg2["points"]
    }
    assert all(
        (round(waypoint["latitude"], 6), round(waypoint["longitude"], 6)) in leg2_track
        for waypoint in tacks
    )
    assert all(
        abs(waypoint["latitude"] - 48.48) > 1e-3 or abs(waypoint["longitude"] + 122.955) > 1e-3
        for waypoint in waypoints
    )
    assert [
        [
            (change["sail"], change["distance_nm"], change["from_seconds"])
            for change in leg["sail_changes"]
        ]
        for leg in plan["legs"]
    ] == [
        [],
        [("Main + Genoa 1", 0.0, 0.0)],
        [("Main + Genoa 2", 0.0, 0.0)],
    ]
    # No point after the start sails inside the polar's 52–150° edge.
    assert all(
        52.0 - 1e-6 <= point["twa_deg"] <= 150.0 + 1e-6
        for leg in plan["legs"]
        for point in leg["points"][1:]
    )
