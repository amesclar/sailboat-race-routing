"""The JSON API: boats, inventory, polars, events, courses and pinned runs."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.models import SAIL_DEFAULTS


@pytest.fixture
def client() -> Iterator[TestClient]:
    application = create_app(Settings(environment="test"), url="sqlite:///:memory:")
    with TestClient(application) as client:
        yield client
    application.state.session_factory.kw["bind"].dispose()


def _boat(client: TestClient, name: str = "Margaret II") -> dict[str, Any]:
    response = client.post(
        "/v1/boats", json={"name": name, "loa_m": 12.0, "beam_m": 3.6, "draft_m": 2.1}
    )
    assert response.status_code == 201, response.text
    return dict(response.json())


def _event(client: TestClient) -> dict[str, Any]:
    response = client.post(
        "/v1/events",
        json={
            "name": "Round the County 2026",
            "starts_on": "2026-11-07",
            "time_zone": "America/Los_Angeles",
            "legs": [
                {"number": 1, "name": "Day one"},
                {"number": 2, "name": "Day two"},
            ],
        },
    )
    assert response.status_code == 201, response.text
    return dict(response.json())


def _course(client: TestClient, leg_id: int, kind: str = "verified") -> dict[str, Any]:
    response = client.post(
        f"/v1/legs/{leg_id}/courses",
        json={
            "kind": kind,
            "source_quote": "Leave Peapod Rocks to starboard",
            "marks": [
                {"name": "Start", "latitude": 48.5, "longitude": -122.9, "position": 0},
                {
                    "name": "Peapod Rocks",
                    "latitude": 48.6,
                    "longitude": -122.8,
                    "rounding": "starboard",
                    "position": 1,
                },
            ],
        },
    )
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
            ],
        },
    )
    assert response.status_code == 201, response.text
    return dict(response.json())


def _run(
    client: TestClient, *, leg_id: int, boat_id: int, polars_id: int, course_id: int
) -> dict[str, Any]:
    response = client.post(
        "/v1/runs",
        json={
            "name": "Sunday morning",
            "leg_id": leg_id,
            "boat_id": boat_id,
            "polar_set_id": polars_id,
            "course_id": course_id,
        },
    )
    assert response.status_code == 201, response.text
    return dict(response.json())


def test_a_new_boat_starts_with_the_default_inventory(client: TestClient) -> None:
    boat = _boat(client)
    assert boat["version"] == 1
    assert [sail["name"] for sail in boat["sails"]] == list(SAIL_DEFAULTS)


def test_a_boat_is_read_changed_and_deleted(client: TestClient) -> None:
    boat = _boat(client)

    assert client.get(f"/v1/boats/{boat['id']}").json()["name"] == "Margaret II"
    assert [item["id"] for item in client.get("/v1/boats").json()] == [boat["id"]]

    changed = client.patch(f"/v1/boats/{boat['id']}", json={"name": "Margaret II again"})
    assert changed.status_code == 200
    assert changed.json()["name"] == "Margaret II again"
    assert changed.json()["version"] == 2
    assert changed.json()["loa_m"] == 12.0

    assert client.delete(f"/v1/boats/{boat['id']}").status_code == 204
    assert client.get(f"/v1/boats/{boat['id']}").status_code == 404


def test_a_patch_leaves_the_fields_it_does_not_name_alone(client: TestClient) -> None:
    boat = _boat(client)
    changed = client.patch(f"/v1/boats/{boat['id']}", json={"loa_m": 12.2})
    assert changed.json()["loa_m"] == 12.2
    assert changed.json()["name"] == "Margaret II"


def test_an_unknown_boat_is_a_404_everywhere(client: TestClient) -> None:
    assert client.get("/v1/boats/999").status_code == 404
    assert client.patch("/v1/boats/999", json={"name": "ghost"}).status_code == 404
    assert client.delete("/v1/boats/999").status_code == 404
    assert client.post("/v1/boats/999/sails", json={"name": "Jib"}).status_code == 404
    assert client.patch("/v1/boats/999/sails/1", json={"name": "Jib"}).status_code == 404
    assert client.delete("/v1/boats/999/sails/1").status_code == 404
    assert client.put("/v1/boats/999/sails/order", json={"ids": [1]}).status_code == 404
    assert client.post(
        "/v1/boats/999/polar-sets",
        json={"name": "x", "source": "y", "confidence": "measured", "points": []},
    ).status_code in {404, 422}


def test_the_inventory_is_added_to_renamed_reordered_and_trimmed(client: TestClient) -> None:
    boat = _boat(client)
    boat_id = boat["id"]

    added = client.post(f"/v1/boats/{boat_id}/sails", json={"name": "Storm jib"})
    assert added.status_code == 201
    assert added.json()["position"] == len(SAIL_DEFAULTS)
    sail_id = added.json()["id"]

    renamed = client.patch(f"/v1/boats/{boat_id}/sails/{sail_id}", json={"name": "Storm jib 2"})
    assert renamed.status_code == 200
    assert renamed.json()["name"] == "Storm jib 2"

    ids = [sail["id"] for sail in client.get(f"/v1/boats/{boat_id}").json()["sails"]]
    reordered = client.put(f"/v1/boats/{boat_id}/sails/order", json={"ids": list(reversed(ids))})
    assert reordered.status_code == 200
    assert [sail["id"] for sail in reordered.json()] == list(reversed(ids))
    assert [sail["position"] for sail in reordered.json()] == list(range(len(ids)))

    assert client.delete(f"/v1/boats/{boat_id}/sails/{sail_id}").status_code == 204
    remaining = client.get(f"/v1/boats/{boat_id}").json()["sails"]
    assert sail_id not in [sail["id"] for sail in remaining]


def test_reordering_must_name_every_sail_exactly_once(client: TestClient) -> None:
    boat = _boat(client)
    ids = [sail["id"] for sail in boat["sails"]]

    partial = client.put(f"/v1/boats/{boat['id']}/sails/order", json={"ids": ids[:-1]})
    assert partial.status_code == 422
    assert "exactly once" in partial.json()["detail"]

    doubled = client.put(f"/v1/boats/{boat['id']}/sails/order", json={"ids": [*ids, ids[0]]})
    assert doubled.status_code == 422


def test_a_sail_that_is_not_on_the_boat_is_a_404(client: TestClient) -> None:
    boat = _boat(client)
    assert (
        client.patch(f"/v1/boats/{boat['id']}/sails/424242", json={"name": "Nope"}).status_code
        == 404
    )
    assert client.delete(f"/v1/boats/{boat['id']}/sails/424242").status_code == 404


def test_a_polar_set_is_stored_with_its_points(client: TestClient) -> None:
    boat = _boat(client)
    polars = _polars(client, boat["id"])
    assert polars["boat_profile_id"] == boat["id"]
    assert polars["confidence"] == "measured"
    assert [point["twa_deg"] for point in polars["points"]] == [45.0, 90.0]


def test_an_event_keeps_its_legs_in_order(client: TestClient) -> None:
    event = _event(client)
    assert [leg["number"] for leg in event["legs"]] == [1, 2]
    assert event["time_zone"] == "America/Los_Angeles"
    assert [item["id"] for item in client.get("/v1/events").json()] == [event["id"]]


def test_a_course_is_stored_against_its_leg_with_its_marks(client: TestClient) -> None:
    event = _event(client)
    leg_id = event["legs"][0]["id"]
    course = _course(client, leg_id)

    assert course["leg_id"] == leg_id
    assert course["version"] == 1
    assert [mark["name"] for mark in course["marks"]] == ["Start", "Peapod Rocks"]
    assert client.get(f"/v1/legs/{leg_id}/courses").json()[0]["id"] == course["id"]


def test_a_course_on_an_unknown_leg_is_a_404(client: TestClient) -> None:
    assert client.get("/v1/legs/999/courses").status_code == 404
    assert (
        client.post(
            "/v1/legs/999/courses",
            json={"kind": "verified", "marks": [{"name": "X", "latitude": 1, "longitude": 2}]},
        ).status_code
        == 404
    )


def test_a_run_pins_the_values_it_was_planned_from(client: TestClient) -> None:
    boat = _boat(client)
    polars = _polars(client, boat["id"])
    event = _event(client)
    leg_id = event["legs"][0]["id"]
    course = _course(client, leg_id)

    run = _run(
        client, leg_id=leg_id, boat_id=boat["id"], polars_id=polars["id"], course_id=course["id"]
    )
    assert run["name"] == "Sunday morning"
    assert run["pins"]["boat"]["name"] == "Margaret II"
    assert run["pins"]["boat"]["version"] == 1
    assert run["pins"]["boat"]["sails"] == list(SAIL_DEFAULTS)
    assert run["pins"]["polars"]["confidence"] == "measured"
    assert run["pins"]["course"]["marks"][1]["rounding"] == "starboard"

    assert client.get(f"/v1/runs/{run['id']}").json()["pins"] == run["pins"]
    assert [item["id"] for item in client.get("/v1/runs").json()] == [run["id"]]
    assert client.delete(f"/v1/runs/{run['id']}").status_code == 204
    assert client.get(f"/v1/runs/{run['id']}").status_code == 404


def test_a_run_refuses_a_polar_set_from_another_boat(client: TestClient) -> None:
    mine = _boat(client, "Margaret II")
    other = _boat(client, "Neighbour")
    polars = _polars(client, other["id"])
    event = _event(client)
    leg_id = event["legs"][0]["id"]
    course = _course(client, leg_id)

    response = client.post(
        "/v1/runs",
        json={
            "name": "Borrowed polars",
            "leg_id": leg_id,
            "boat_id": mine["id"],
            "polar_set_id": polars["id"],
            "course_id": course["id"],
        },
    )
    assert response.status_code == 409
    assert "does not belong to boat" in response.json()["detail"]


def test_a_run_refuses_a_course_from_another_leg(client: TestClient) -> None:
    boat = _boat(client)
    polars = _polars(client, boat["id"])
    event = _event(client)
    first, second = event["legs"]
    course = _course(client, second["id"])

    response = client.post(
        "/v1/runs",
        json={
            "name": "Wrong leg",
            "leg_id": first["id"],
            "boat_id": boat["id"],
            "polar_set_id": polars["id"],
            "course_id": course["id"],
        },
    )
    assert response.status_code == 409
    assert "does not belong to leg" in response.json()["detail"]


def test_a_run_with_an_unknown_leg_boat_polar_set_or_course_is_a_404(client: TestClient) -> None:
    boat = _boat(client)
    polars = _polars(client, boat["id"])
    event = _event(client)
    leg_id = event["legs"][0]["id"]
    course = _course(client, leg_id)
    payload = {
        "name": "Missing",
        "leg_id": leg_id,
        "boat_id": boat["id"],
        "polar_set_id": polars["id"],
        "course_id": course["id"],
    }

    assert client.post("/v1/runs", json={**payload, "leg_id": 999}).status_code == 404
    assert client.post("/v1/runs", json={**payload, "boat_id": 999}).status_code == 404
    assert client.post("/v1/runs", json={**payload, "polar_set_id": 999}).status_code == 404
    assert client.post("/v1/runs", json={**payload, "course_id": 999}).status_code == 404


def test_a_run_exports_and_imports_back_identically(client: TestClient) -> None:
    boat = _boat(client)
    polars = _polars(client, boat["id"])
    event = _event(client)
    leg_id = event["legs"][0]["id"]
    course = _course(client, leg_id)
    run = _run(
        client, leg_id=leg_id, boat_id=boat["id"], polars_id=polars["id"], course_id=course["id"]
    )

    exported = client.get(f"/v1/runs/{run['id']}/export")
    assert exported.status_code == 200
    document = exported.json()
    assert document["format"] == "sailboat-run/v1"
    assert document["name"] == "Sunday morning"

    imported = client.post(f"/v1/legs/{leg_id}/runs/import", json=document)
    assert imported.status_code == 201
    replayed = client.get(f"/v1/runs/{imported.json()['id']}/export").json()
    assert replayed["pins"] == document["pins"]
    assert replayed["name"] == document["name"]


def test_importing_a_run_for_an_unknown_leg_is_a_404(client: TestClient) -> None:
    document = {
        "format": "sailboat-run/v1",
        "name": "Orphan",
        "exported_at": "2026-12-05T00:00:00Z",
        "pins": {},
    }
    assert client.post("/v1/legs/999/runs/import", json=document).status_code == 404


def test_a_document_in_another_format_is_refused(client: TestClient) -> None:
    event = _event(client)
    leg_id = event["legs"][0]["id"]
    document = {
        "format": "something-else/v9",
        "name": "Orphan",
        "exported_at": "2026-12-05T00:00:00Z",
        "pins": {},
    }
    assert client.post(f"/v1/legs/{leg_id}/runs/import", json=document).status_code == 422


def test_an_unknown_run_is_a_404(client: TestClient) -> None:
    assert client.get("/v1/runs/999").status_code == 404
    assert client.get("/v1/runs/999/export").status_code == 404
    assert client.delete("/v1/runs/999").status_code == 404
