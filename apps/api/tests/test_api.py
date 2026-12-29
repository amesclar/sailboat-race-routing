"""The JSON API: boats, inventory, polars, events, courses and pinned runs."""

from __future__ import annotations

import base64
import io
import re
from collections.abc import Iterator
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any
from xml.etree import ElementTree

import httpx
import pytest
import xmlschema
from fastapi.testclient import TestClient
from openpyxl import Workbook
from pypdf import PdfReader
from weather_core.providers.open_meteo import QuotaExceededError

from app.config import Settings
from app.evaluate import Conditions
from app.exports import CSV_COLUMNS, GPX_NAMESPACE, MAX_GPX_WAYPOINTS, format_time
from app.gpxcheck import SCHEMA_PATH
from app.main import create_app
from app.models import SAIL_DEFAULTS, BoatProfile, BoatType
from app.planning import (
    ProbeReadings,
    _probe_readings,
    no_current_warning,
    plan_field,
    plan_window,
    sampled_conditions,
)
from app.polars import SEED_TWA, SEED_TWS, generic_j120
from app.routing import HeldField, PlaceField, ProbeField, SeriesField, WindProbe
from app.schemas import ConditionsIn, PlanIn
from app.weather import (
    ConditionsError,
    ConditionsService,
    CurrentSample,
    Mode,
    PlaceCurrent,
    Provenance,
    RecordedSource,
    Wind,
    WindSample,
    conditions_series,
)
from tests.boat_helpers import add_boat, boat_type_id
from tests.support import upload_generic_polar

FIXTURES = Path(__file__).resolve().parents[3] / "fixtures" / "weather"


@pytest.fixture
def client() -> Iterator[TestClient]:
    application = create_app(Settings(environment="test"), url="sqlite:///:memory:")
    with TestClient(application) as client:
        yield client
    application.state.session_factory.kw["bind"].dispose()


@pytest.fixture
def weather_client() -> Iterator[TestClient]:
    """A client whose conditions come from the committed recording, not the network."""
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


class _NoCurrent(RecordedSource):
    """The recording, with every current station failing to answer (SCRUM-1368)."""

    def current(self, station: object, start: date, end: date) -> object:
        raise ConditionsError(f"{station} is not answering")


@pytest.fixture
def no_current_client() -> Iterator[TestClient]:
    """A client whose weather has wind and waves but no water current at all."""
    application = create_app(
        Settings(environment="test"),
        url="sqlite:///:memory:",
        conditions=ConditionsService(
            _NoCurrent(FIXTURES),
            clock=lambda: datetime(2026, 12, 5, 21, 30, tzinfo=UTC),
        ),
    )
    with TestClient(application) as client:
        yield client
    application.state.session_factory.kw["bind"].dispose()


class _WaveSource(RecordedSource):
    """The recording, with one sea cell that actually has waves in it."""

    def waves(self, latitude: float, longitude: float, start: date, end: date) -> object:
        return {
            "hourly": {
                "time": [f"{start}T10:00"],
                "wave_height": [1.4],
                "wave_period": [7.2],
                "wave_direction": [210],
            }
        }


@pytest.fixture()
def wave_client() -> Iterator[TestClient]:
    """A client whose wave grid has a sea point, so the waves part of the body is exercised."""
    application = create_app(
        Settings(environment="test"),
        url="sqlite:///:memory:",
        conditions=ConditionsService(
            _WaveSource(FIXTURES),
            clock=lambda: datetime(2026, 12, 5, 21, 30, tzinfo=UTC),
        ),
    )
    with TestClient(application) as client:
        yield client
    application.state.session_factory.kw["bind"].dispose()


def _boat(
    client: TestClient, name: str = "Margaret II", *, hull: str = "Express 37"
) -> dict[str, Any]:
    return add_boat(client, name, hull, dims={"loa_m": 12.0, "beam_m": 3.6, "draft_m": 2.1})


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
            # Water, not the island the first draft named: the plan now reads the land grid, and
            # a course drawn over San Juan Island is a gap (SCRUM-1107).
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


def test_a_boat_can_be_saved_with_its_own_inventory(client: TestClient) -> None:
    """The form's list reaches the stored sails, in the order the crew typed (SCRUM-1011)."""
    response = client.post(
        "/v1/boats",
        json={
            "name": "Ariel",
            "boat_type_id": boat_type_id(client),
            "sails": ["Mainsail", "J1", "J2", "Spinnaker medium"],
        },
    )
    assert response.status_code == 201, response.text
    sails = response.json()["sails"]
    assert [sail["name"] for sail in sails] == ["Mainsail", "J1", "J2", "Spinnaker medium"]
    assert [sail["position"] for sail in sails] == [0, 1, 2, 3]


def test_a_blank_name_in_the_inventory_is_dropped(client: TestClient) -> None:
    response = client.post(
        "/v1/boats",
        json={"name": "Ariel", "boat_type_id": boat_type_id(client), "sails": ["Mainsail", " "]},
    )
    assert [sail["name"] for sail in response.json()["sails"]] == ["Mainsail"]


def test_an_edit_replaces_the_inventory_and_keeps_the_rest(client: TestClient) -> None:
    boat = _boat(client)
    changed = client.patch(f"/v1/boats/{boat['id']}", json={"sails": ["Mainsail", "J3"]})
    assert changed.status_code == 200
    assert [sail["name"] for sail in changed.json()["sails"]] == ["Mainsail", "J3"]
    assert changed.json()["name"] == "Margaret II"
    assert changed.json()["version"] == 2


def test_an_edit_that_names_no_sails_keeps_the_inventory(client: TestClient) -> None:
    boat = _boat(client)
    changed = client.patch(f"/v1/boats/{boat['id']}", json={"name": "Ariel"})
    assert [sail["name"] for sail in changed.json()["sails"]] == list(SAIL_DEFAULTS)


def test_an_empty_inventory_is_refused(client: TestClient) -> None:
    """A boat with no sails cannot be planned, so the request is refused rather than stored."""
    empty = {"name": "Ariel", "boat_type_id": boat_type_id(client), "sails": []}
    assert client.post("/v1/boats", json=empty).status_code == 422
    boat = _boat(client)
    assert client.patch(f"/v1/boats/{boat['id']}", json={"sails": []}).status_code == 422


def test_a_boat_is_read_changed_and_deleted(client: TestClient) -> None:
    boat = _boat(client)

    assert client.get(f"/v1/boats/{boat['id']}").json()["name"] == "Margaret II"
    rows = client.get("/v1/boats").json()
    assert boat["id"] in [item["id"] for item in rows]

    changed = client.patch(f"/v1/boats/{boat['id']}", json={"name": "Margaret II again"})
    assert changed.status_code == 200
    assert changed.json()["name"] == "Margaret II again"
    assert changed.json()["version"] == 2
    assert changed.json()["boat_type_id"] == boat["boat_type_id"]

    assert client.delete(f"/v1/boats/{boat['id']}").status_code == 204
    assert client.get(f"/v1/boats/{boat['id']}").status_code == 404


def test_a_patch_leaves_the_fields_it_does_not_name_alone(client: TestClient) -> None:
    boat = _boat(client)
    changed = client.patch(f"/v1/boats/{boat['id']}", json={"adjustment_factor": 1.1})
    assert changed.json()["adjustment_factor"] == 1.1
    assert changed.json()["change_margin"] == 0.02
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
    # The table is the hull's (SCRUM-973): this boat's first upload names the class it sails.
    hulls = {entry["name"]: entry for entry in client.get("/v1/boat-types").json()}
    assert "Express 37" in hulls
    assert polars["boat_type_id"] == hulls["Express 37"]["id"]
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


def test_a_mark_note_is_stored_and_read_back_and_a_blank_one_is_dropped(
    client: TestClient,
) -> None:
    event = _event(client)
    leg_id = event["legs"][0]["id"]
    course = client.post(
        f"/v1/legs/{leg_id}/courses",
        json={
            "kind": "verified",
            "marks": [
                {
                    "name": "Start",
                    "latitude": 48.5,
                    "longitude": -122.9,
                    "note": "  leave to port  ",
                },
                {"name": "Finish", "latitude": 48.6, "longitude": -122.8, "note": "   "},
            ],
        },
    ).json()

    assert [mark["note"] for mark in course["marks"]] == ["leave to port", None]
    # A note that names a side steers nothing by itself: the rounding field stays empty (SCRUM-758).
    assert course["marks"][0]["rounding"] is None
    read = client.get(f"/v1/legs/{leg_id}/courses").json()[0]
    assert [mark["note"] for mark in read["marks"]] == ["leave to port", None]

    # The note goes with its mark: deleting the course removes it too.
    assert client.delete(f"/v1/courses/{course['id']}").status_code == 204
    assert client.get(f"/v1/legs/{leg_id}/courses").json() == []


def test_a_course_on_an_unknown_leg_is_a_404(client: TestClient) -> None:
    assert client.get("/v1/legs/999/courses").status_code == 404
    assert (
        client.post(
            "/v1/legs/999/courses",
            json={"kind": "verified", "marks": [{"name": "X", "latitude": 1, "longitude": 2}]},
        ).status_code
        == 404
    )


def test_a_stored_course_says_when_it_was_stored(client: TestClient) -> None:
    event = _event(client)
    course = _course(client, event["legs"][0]["id"])
    assert course["created_at"] is not None


def test_a_stored_course_is_deleted_with_its_marks(client: TestClient) -> None:
    event = _event(client)
    leg_id = event["legs"][0]["id"]
    course = _course(client, leg_id)

    assert client.delete(f"/v1/courses/{course['id']}").status_code == 204
    assert client.get(f"/v1/legs/{leg_id}/courses").json() == []
    assert client.delete(f"/v1/courses/{course['id']}").status_code == 404


def test_a_course_a_saved_run_pins_is_not_deleted(client: TestClient) -> None:
    boat = _boat(client)
    polars = _polars(client, boat["id"])
    event = _event(client)
    leg_id = event["legs"][0]["id"]
    course = _course(client, leg_id)
    _run(client, leg_id=leg_id, boat_id=boat["id"], polars_id=polars["id"], course_id=course["id"])

    refused = client.delete(f"/v1/courses/{course['id']}")

    assert refused.status_code == 409
    assert "Sunday morning" in refused.json()["detail"]
    assert client.get(f"/v1/legs/{leg_id}/courses").json()[0]["id"] == course["id"]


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
    # Its own hull holds a table (SCRUM-1092): without one the refusal names the type instead of
    # the mismatch this test is about.
    _polars(client, mine["id"])
    other = _boat(client, "Neighbour", hull="Olson 30")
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
    assert "is not the table of boat" in response.json()["detail"]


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


def _seed_polar(client: TestClient, boat_id: int) -> dict[str, Any]:
    """A table the crew uploaded: no polar ships any more (SCRUM-960)."""
    return upload_generic_polar(client, boat_id)


def _seed_csv() -> str:
    grid = {(twa, tws): speed for twa, tws, speed in generic_j120()}
    lines = ["TWA/TWS," + ",".join(f"{tws:g}" for tws in SEED_TWS)]
    lines += [
        f"{twa:g}," + ",".join(f"{grid[(twa, tws)]:g}" for tws in SEED_TWS) for twa in SEED_TWA
    ]
    return "\n".join(lines)


def test_a_boats_polar_is_labelled_and_omits_the_24_kt_column(
    client: TestClient,
) -> None:
    boat = _boat(client)
    polars = _seed_polar(client, boat["id"])

    assert polars["confidence"] == "generic"
    assert "windregatta.com" in polars["source"]
    assert {point["tws_knots"] for point in polars["points"]} == set(SEED_TWS)
    assert len(polars["points"]) == len(SEED_TWA) * len(SEED_TWS)
    assert [item["id"] for item in client.get(f"/v1/boats/{boat['id']}/polar-sets").json()] == [
        polars["id"]
    ]


def test_a_boatspeed_is_interpolated_and_carries_its_label(client: TestClient) -> None:
    boat = _boat(client)
    polars = _seed_polar(client, boat["id"])
    url = f"/v1/boats/{boat['id']}/polar-sets/{polars['id']}/speed"

    exact = client.get(url, params={"twa": 90, "tws": 10}).json()
    assert exact["speed_knots"] == pytest.approx(7.80)
    assert exact["outside_range"] is False
    assert exact["confidence"] == "generic"
    assert exact["source"] == polars["source"]

    between = client.get(url, params={"twa": 67.5, "tws": 9}).json()
    assert between["speed_knots"] == pytest.approx((7.08 + 7.61 + 7.22 + 7.74) / 4)

    beyond = client.get(url, params={"twa": 90, "tws": 24}).json()
    assert beyond["speed_knots"] == pytest.approx(9.00)
    assert beyond["outside_range"] is True


def test_a_polar_query_outside_the_grid_is_refused(client: TestClient) -> None:
    boat = _boat(client)
    polars = _seed_polar(client, boat["id"])
    url = f"/v1/boats/{boat['id']}/polar-sets/{polars['id']}/speed"

    assert client.get(url, params={"twa": 200, "tws": 10}).status_code == 422
    assert client.get(url, params={"twa": 90, "tws": 0}).status_code == 422
    assert client.get(url, params={"twa": 90, "tws": 10}).status_code == 200


def test_another_boats_polar_is_refused(client: TestClient) -> None:
    mine = _boat(client, "Margaret II")
    other = _boat(client, "Sockeye", hull="Olson 30")
    polars = _seed_polar(client, mine["id"])

    response = client.get(
        f"/v1/boats/{other['id']}/polar-sets/{polars['id']}/speed",
        params={"twa": 90, "tws": 10},
    )
    assert response.status_code == 409
    assert (
        client.get(
            f"/v1/boats/{mine['id']}/polar-sets/999/speed", params={"twa": 90, "tws": 10}
        ).status_code
        == 404
    )
    assert client.get("/v1/boats/999/polar-sets").status_code == 404


def test_a_csv_polar_is_imported_with_its_label(client: TestClient) -> None:
    boat = _boat(client)
    response = client.post(
        f"/v1/boats/{boat['id']}/polar-sets/import",
        json={"name": "Class page", "data": _seed_csv()},
    )
    assert response.status_code == 201, response.text
    imported = response.json()
    assert imported["confidence"] == "measured"
    assert imported["source"] == "CSV upload through the JSON API"
    assert len(imported["points"]) == len(SEED_TWA) * len(SEED_TWS)

    url = f"/v1/boats/{boat['id']}/polar-sets/{imported['id']}/speed"
    seeded = _seed_polar(client, boat["id"])
    seeded_url = f"/v1/boats/{boat['id']}/polar-sets/{seeded['id']}/speed"
    for params in ({"twa": 90, "tws": 10}, {"twa": 45.5, "tws": 11.5}):
        assert client.get(url, params=params).json()["speed_knots"] == pytest.approx(
            client.get(seeded_url, params=params).json()["speed_knots"]
        )


def test_a_malformed_polar_is_refused_with_the_cell_at_fault(client: TestClient) -> None:
    boat = _boat(client)
    response = client.post(
        f"/v1/boats/{boat['id']}/polar-sets/import",
        json={"name": "Broken", "data": "TWA/TWS,4,6\n52,4.16,abc"},
    )
    assert response.status_code == 400
    assert "row 2, column 3" in response.json()["detail"]


def test_a_bad_workbook_is_refused(client: TestClient) -> None:
    boat = _boat(client)
    url = f"/v1/boats/{boat['id']}/polar-sets/import"

    not_base64 = client.post(url, json={"name": "x", "format": "xlsx", "data": "%%%"})
    assert not_base64.status_code == 400

    not_a_workbook = client.post(
        url,
        json={
            "name": "x",
            "format": "xlsx",
            "data": base64.b64encode(b"not a spreadsheet").decode(),
        },
    )
    assert not_a_workbook.status_code == 400
    assert "could not be read" in not_a_workbook.json()["detail"]


def test_a_workbook_polar_is_imported(client: TestClient) -> None:
    boat = _boat(client)
    grid = {(twa, tws): speed for twa, tws, speed in generic_j120()}
    workbook = Workbook()
    sheet = workbook.active
    assert sheet is not None
    sheet.append(["TWA/TWS", *SEED_TWS])
    for twa in SEED_TWA:
        sheet.append([twa, *(grid[(twa, tws)] for tws in SEED_TWS)])
    buffer = io.BytesIO()
    workbook.save(buffer)

    response = client.post(
        f"/v1/boats/{boat['id']}/polar-sets/import",
        json={
            "name": "From Excel",
            "format": "xlsx",
            "data": base64.b64encode(buffer.getvalue()).decode(),
            "source": "Spreadsheet from the owner",
            "confidence": "measured",
        },
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["source"] == "Spreadsheet from the owner"
    assert len(body["points"]) == len(SEED_TWA) * len(SEED_TWS)


def test_an_estimated_polar_is_labelled_as_one(client: TestClient) -> None:
    boat = _boat(client)
    response = client.post(
        f"/v1/boats/{boat['id']}/polar-sets/estimate",
        json={"name": "Estimated", "loa_m": 12.0, "beam_m": 3.6, "draft_m": 2.1},
    )
    assert response.status_code == 201, response.text
    estimated = response.json()
    assert estimated["confidence"] == "estimated"
    assert "not a measurement" in estimated["source"]

    url = f"/v1/boats/{boat['id']}/polar-sets/{estimated['id']}/speed"
    speed = client.get(url, params={"twa": 120, "tws": 20}).json()
    assert speed["confidence"] == "estimated"
    assert speed["speed_knots"] > 0


def test_an_estimate_without_a_usable_length_is_refused(client: TestClient) -> None:
    boat = _boat(client)
    response = client.post(
        f"/v1/boats/{boat['id']}/polar-sets/estimate", json={"name": "Estimated", "loa_m": 0}
    )
    assert response.status_code == 422


def test_a_polar_is_imported_through_a_column_mapping(client: TestClient) -> None:
    boat = _boat(client)
    text = "\n".join(
        [
            "J/120 class polar, windregatta.com,,",
            "Note,TWA/TWS,4,6",
            "ignore,52,4.16,5.76",
            "ignore,60,4.49,6.07",
        ]
    )
    response = client.post(
        f"/v1/boats/{boat['id']}/polar-sets/import",
        json={"name": "Mapped", "data": text, "header_row": 1, "twa_column": 1},
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert len(body["points"]) == 4
    url = f"/v1/boats/{boat['id']}/polar-sets/{body['id']}/speed"
    speed = client.get(url, params={"twa": 60, "tws": 6}).json()
    assert speed["speed_knots"] == pytest.approx(6.07)


def test_a_polar_import_with_a_wrong_mapping_names_the_row(client: TestClient) -> None:
    boat = _boat(client)
    response = client.post(
        f"/v1/boats/{boat['id']}/polar-sets/import",
        json={"name": "Mapped", "data": "TWA/TWS,4,6\n52,1,2", "header_row": 7},
    )
    assert response.status_code == 400
    assert "header row 8" in response.json()["detail"]


def _plan_body(course_id: int, boat_id: int, polar_set_id: int) -> dict[str, Any]:
    """One plan request: a posted course, the seeded polar and a beam reach in a northerly."""
    return {
        "course_id": course_id,
        "boat_id": boat_id,
        "polar_set_id": polar_set_id,
        "starts_at": "2026-11-07T16:00:00+00:00",
        "conditions": {
            "wind_from_deg": 90.0,
            "wind_knots": 12.0,
            "current_set_deg": 0.0,
            "current_drift_knots": 0.5,
        },
    }


def _seeded(client: TestClient, boat_id: int) -> dict[str, Any]:
    return upload_generic_polar(client, boat_id)


def test_a_leg_is_planned_from_a_course_polar_and_two_vectors(client: TestClient) -> None:
    boat = _boat(client)
    leg = _event(client)["legs"][0]
    course = _course(client, leg["id"])
    polars = _seeded(client, boat["id"])

    response = client.post(
        f"/v1/legs/{leg['id']}/plans", json=_plan_body(course["id"], boat["id"], polars["id"])
    )
    assert response.status_code == 200, response.text
    plan = response.json()
    assert plan["course_kind"] == "verified"
    assert len(plan["legs"]) == 1
    leg_plan = plan["legs"][0]
    assert leg_plan["sail"]
    assert leg_plan["arrived_at"] > leg_plan["started_at"]
    assert plan["duration_seconds"] > 0
    assert not any("not verified" in warning for warning in plan["warnings"])


def test_an_unconfirmed_course_is_refused_until_the_crew_confirms_it(client: TestClient) -> None:
    """The published course is not a routing input: confirmation is the gate (SCRUM-640)."""
    boat = _boat(client)
    leg = _event(client)["legs"][0]
    course = _course(client, leg["id"], kind="official")
    polars = _seeded(client, boat["id"])

    response = client.post(
        f"/v1/legs/{leg['id']}/plans", json=_plan_body(course["id"], boat["id"], polars["id"])
    )
    assert response.status_code == 409, response.text
    assert "not confirmed" in response.json()["detail"]


def test_a_leg_carries_the_warning_that_is_about_it(client: TestClient) -> None:
    """The run page puts a warning beside its leg, so the JSON leg owns the sentence too."""
    boat = _boat(client)
    leg = _event(client)["legs"][0]
    course = _course(client, leg["id"])
    polars = _seeded(client, boat["id"])

    # Sailing the posted course straight into the wind puts its one leg inside the seed's upwind
    # edge, so the leg is flagged and there is nobody else to put the sentence on.
    body = _plan_body(course["id"], boat["id"], polars["id"])
    body["conditions"] = {**body["conditions"], "wind_from_deg": 34.0}
    plan = client.post(f"/v1/legs/{leg['id']}/plans", json=body).json()
    flagged = plan["legs"][0]
    assert flagged["outside_range"] is True
    leg_line = next(warning for warning in flagged["warnings"] if warning.startswith("leg 1"))
    assert "leg 1" in leg_line
    assert leg_line in plan["warnings"]


def test_a_clean_leg_carries_no_warning(client: TestClient) -> None:
    boat = _boat(client)
    leg = _event(client)["legs"][0]
    course = _course(client, leg["id"])
    polars = _seeded(client, boat["id"])
    body = _plan_body(course["id"], boat["id"], polars["id"])
    # 124° of wind over a 34° leg is a 90° beam reach: inside the table, nothing to warn about.
    body["conditions"] = {**body["conditions"], "wind_from_deg": 124.0}

    plan = client.post(f"/v1/legs/{leg['id']}/plans", json=body).json()
    assert plan["legs"][0]["outside_range"] is False
    assert not any("needs a tack" in warning for warning in plan["legs"][0]["warnings"])
    assert not any("needs a tack" in warning for warning in plan["warnings"])


def test_a_custom_crossover_table_is_used(client: TestClient) -> None:
    boat = _boat(client)
    leg = _event(client)["legs"][0]
    course = _course(client, leg["id"])
    polars = _seeded(client, boat["id"])
    body = _plan_body(course["id"], boat["id"], polars["id"])
    body["crossover"] = [
        {
            "sail": "Spinnaker heavy",
            "twa_min": 0.0,
            "twa_max": 180.0,
            "tws_min": 0.0,
            "tws_max": 60.0,
            "factor": 1.0,
        }
    ]
    plan = client.post(f"/v1/legs/{leg['id']}/plans", json=body).json()
    assert [leg_plan["sail"] for leg_plan in plan["legs"]] == ["Main + Spinnaker heavy"]


def test_planning_unknown_things_is_a_404(client: TestClient) -> None:
    boat = _boat(client)
    leg = _event(client)["legs"][0]
    course = _course(client, leg["id"])
    polars = _seeded(client, boat["id"])

    assert (
        client.post(
            "/v1/legs/9999/plans", json=_plan_body(course["id"], boat["id"], polars["id"])
        ).status_code
        == 404
    )
    assert (
        client.post(
            f"/v1/legs/{leg['id']}/plans", json=_plan_body(9999, boat["id"], polars["id"])
        ).status_code
        == 404
    )
    assert (
        client.post(
            f"/v1/legs/{leg['id']}/plans", json=_plan_body(course["id"], 9999, polars["id"])
        ).status_code
        == 404
    )
    assert (
        client.post(
            f"/v1/legs/{leg['id']}/plans", json=_plan_body(course["id"], boat["id"], 9999)
        ).status_code
        == 404
    )


def test_a_plan_naming_what_it_does_not_own_is_a_409(client: TestClient) -> None:
    first = _boat(client, "Margaret II")
    second = _boat(client, "Selkie", hull="Olson 30")
    event = _event(client)
    first_leg = event["legs"][0]["id"]
    other_course = _course(client, event["legs"][1]["id"])
    own_polars = _seeded(client, first["id"])

    wrong_course = client.post(
        f"/v1/legs/{first_leg}/plans",
        json=_plan_body(other_course["id"], first["id"], own_polars["id"]),
    )
    assert wrong_course.status_code == 409, wrong_course.text
    assert "does not belong to leg" in wrong_course.json()["detail"]

    same_leg_course = _course(client, first_leg)
    other_polars = _seeded(client, second["id"])
    wrong_boat = client.post(
        f"/v1/legs/{first_leg}/plans",
        json=_plan_body(same_leg_course["id"], first["id"], other_polars["id"]),
    )
    assert wrong_boat.status_code == 409, wrong_boat.text
    assert "is not the table of boat" in wrong_boat.json()["detail"]


def test_a_plan_with_a_start_without_a_timezone_is_refused(client: TestClient) -> None:
    boat = _boat(client)
    leg = _event(client)["legs"][0]
    course = _course(client, leg["id"])
    polars = _seeded(client, boat["id"])
    body = _plan_body(course["id"], boat["id"], polars["id"])
    body["starts_at"] = "2026-11-07T16:00:00"

    response = client.post(f"/v1/legs/{leg['id']}/plans", json=body)
    assert response.status_code == 422, response.text
    assert "timezone" in response.json()["detail"]


def test_a_course_with_a_duplicate_mark_is_refused_by_name(client: TestClient) -> None:
    boat = _boat(client)
    leg = _event(client)["legs"][0]
    polars = _seeded(client, boat["id"])
    course = client.post(
        f"/v1/legs/{leg['id']}/courses",
        json={
            "kind": "verified",
            "marks": [
                {"name": "Start", "latitude": 48.5, "longitude": -122.9},
                {"name": "Start again", "latitude": 48.5, "longitude": -122.9},
            ],
        },
    ).json()

    response = client.post(
        f"/v1/legs/{leg['id']}/plans", json=_plan_body(course["id"], boat["id"], polars["id"])
    )
    assert response.status_code == 422, response.text
    assert "leg 1" in response.json()["detail"]


def test_a_reversed_crossover_band_is_refused_before_it_plans(client: TestClient) -> None:
    boat = _boat(client)
    leg = _event(client)["legs"][0]
    course = _course(client, leg["id"])
    polars = _seeded(client, boat["id"])
    body = _plan_body(course["id"], boat["id"], polars["id"])
    body["crossover"] = [
        {
            "sail": "Reversed",
            "twa_min": 120.0,
            "twa_max": 60.0,
            "tws_min": 20.0,
            "tws_max": 10.0,
            "factor": 1.0,
        }
    ]
    response = client.post(f"/v1/legs/{leg['id']}/plans", json=body)
    assert response.status_code == 422, response.text
    assert "reversed" in response.text


def test_a_reversed_wind_band_is_refused_before_it_plans(client: TestClient) -> None:
    boat = _boat(client)
    leg = _event(client)["legs"][0]
    course = _course(client, leg["id"])
    polars = _seeded(client, boat["id"])
    body = _plan_body(course["id"], boat["id"], polars["id"])
    body["crossover"] = [
        {
            "sail": "Reversed wind",
            "twa_min": 0.0,
            "twa_max": 180.0,
            "tws_min": 20.0,
            "tws_max": 10.0,
            "factor": 1.0,
        }
    ]
    response = client.post(f"/v1/legs/{leg['id']}/plans", json=body)
    assert response.status_code == 422, response.text
    assert "reversed" in response.text


def test_a_rule_naming_a_sail_the_boat_lacks_plans_and_warns(client: TestClient) -> None:
    """A crew table is accepted, and the leg says the sail it names is not on board (SCRUM-976)."""
    boat = _boat(client)
    leg = _event(client)["legs"][0]
    course = _course(client, leg["id"])
    polars = _seeded(client, boat["id"])
    body = _plan_body(course["id"], boat["id"], polars["id"])
    body["crossover"] = [
        {
            "sail": "Code zero",
            "twa_min": 0.0,
            "twa_max": 180.0,
            "tws_min": 0.0,
            "tws_max": 60.0,
            "factor": 1.0,
        }
    ]
    response = client.post(f"/v1/legs/{leg['id']}/plans", json=body)
    assert response.status_code == 200, response.text
    plan = response.json()
    assert plan["legs"][0]["sail"] == "Main + Code zero"
    assert "which is not in the boat's inventory" in " ".join(plan["warnings"])
    assert "Code zero" in " ".join(plan["warnings"])


def test_a_boat_with_no_sails_cannot_be_planned(client: TestClient) -> None:
    """An empty inventory is refused by name rather than planned with no sail."""
    boat = _boat(client)
    leg = _event(client)["legs"][0]
    course = _course(client, leg["id"])
    polars = _seeded(client, boat["id"])
    for sail in boat["sails"]:
        client.delete(f"/v1/boats/{boat['id']}/sails/{sail['id']}")
    body = _plan_body(course["id"], boat["id"], polars["id"])
    response = client.post(f"/v1/legs/{leg['id']}/plans", json=body)
    assert response.status_code == 422, response.text
    assert "carries no sails" in response.json()["detail"]


# The schema the export path itself validates against, so the test and the server read one file.
GPX_SCHEMA = SCHEMA_PATH
Body = dict[str, Any]


def _exported(client: TestClient, leg_id: int, body: Body, suffix: str) -> httpx.Response:
    response: httpx.Response = client.post(f"/v1/legs/{leg_id}/plans{suffix}", json=body)
    assert response.status_code == 200, response.text
    return response


def test_the_gpx_validates_against_the_1_1_schema(client: TestClient) -> None:
    """Not 'looks like GPX': checked against the schema a plotter checks it against."""
    boat = _boat(client)
    leg = _event(client)["legs"][0]
    course = _course(client, leg["id"])
    polars = _seeded(client, boat["id"])

    response = _exported(
        client, leg["id"], _plan_body(course["id"], boat["id"], polars["id"]), "/gpx"
    )
    assert response.headers["content-type"].startswith("application/gpx+xml")
    assert "plan-leg-" in response.headers["content-disposition"]

    document = ElementTree.fromstring(response.text)
    assert len(document.findall(f"{{{GPX_NAMESPACE}}}wpt")) == 2
    xmlschema.XMLSchema(GPX_SCHEMA).validate(source=response.text)


def test_the_waypoints_are_the_same_in_the_plan_the_gpx_and_the_csv(client: TestClient) -> None:
    """The map, the plotter and the sheet must name a mark the same way."""
    boat = _boat(client)
    leg = _event(client)["legs"][0]
    course = _course(client, leg["id"])
    polars = _seeded(client, boat["id"])
    body = _plan_body(course["id"], boat["id"], polars["id"])

    plan = client.post(f"/v1/legs/{leg['id']}/plans", json=body).json()
    document = ElementTree.fromstring(_exported(client, leg["id"], body, "/gpx").text)
    csv_rows = _exported(client, leg["id"], body, ".csv").text.splitlines()

    from_plan = [plan["legs"][0]["from_waypoint"], plan["legs"][0]["to_waypoint"]]
    from_gpx = [
        element.text
        for element in document.findall(f"{{{GPX_NAMESPACE}}}wpt/{{{GPX_NAMESPACE}}}name")
    ]
    # The CSV adds one row per plan waypoint (SCRUM-1424); the mark rows are the course labels.
    from_csv = [
        row.split(",")[1]
        for row in csv_rows[1:]
        if not row.startswith("#") and row.split(",")[6] == "mark"
    ]
    assert from_plan == from_gpx == from_csv == ["M01", "M02"]


def test_the_csv_times_are_the_plans_arrival_times(client: TestClient) -> None:
    """A second of drift between the screen and the sheet is a bug nobody sees."""
    boat = _boat(client)
    leg = _event(client)["legs"][0]
    course = _course(client, leg["id"])
    polars = _seeded(client, boat["id"])
    body = _plan_body(course["id"], boat["id"], polars["id"])

    plan = client.post(f"/v1/legs/{leg['id']}/plans", json=body).json()
    rows = _exported(client, leg["id"], body, ".csv").text.splitlines()
    assert rows[0].split(",") == list(CSV_COLUMNS)
    assert rows[1].split(",")[3] == "start"

    arrival = rows[2].split(",")[0]
    assert arrival == format_time(datetime.fromisoformat(plan["legs"][0]["arrived_at"]))
    assert datetime.fromisoformat(arrival.replace("Z", "+00:00")) == datetime.fromisoformat(
        plan["legs"][0]["arrived_at"]
    )


def test_a_flagged_leg_is_visible_in_both_files(client: TestClient) -> None:
    """A leg off the polar's table is flagged on the sheet and named in the track."""
    boat = _boat(client)
    leg = _event(client)["legs"][0]
    # Due east into wind from the east: TWA near zero, which no keelboat holds, so the leg is
    # flagged rather than quietly priced at the polar's edge.
    course = client.post(
        f"/v1/legs/{leg['id']}/courses",
        json={
            "kind": "verified",
            "source_quote": "Leave the bank to port",
            "marks": [
                # Water, not the island the first draft named (SCRUM-1107).
                {"name": "Start", "latitude": 48.3, "longitude": -123.05, "position": 0},
                {"name": "East mark", "latitude": 48.3, "longitude": -123.01, "position": 1},
            ],
        },
    ).json()
    polars = _seeded(client, boat["id"])
    body = _plan_body(course["id"], boat["id"], polars["id"])

    plan = client.post(f"/v1/legs/{leg['id']}/plans", json=body).json()
    assert plan["legs"][0]["outside_range"] is True, "the fixture leg is meant to be off the table"

    rows = _exported(client, leg["id"], body, ".csv").text.splitlines()
    assert rows[2].split(",")[-1] == "true"
    document = ElementTree.fromstring(_exported(client, leg["id"], body, "/gpx").text)
    description = document.find(f"{{{GPX_NAMESPACE}}}trk/{{{GPX_NAMESPACE}}}desc")
    assert description is not None and "leg 1" in (description.text or "")


def test_a_routed_plan_is_the_plan_the_exports_print(client: TestClient) -> None:
    """A route the engine cannot find falls back to straight lines, with a leg warning (SCRUM-1465).

    A straight answer is internal only: the plan carries the warning on the plan and on the leg,
    and the same plan goes to the exports and print.
    """
    boat = _boat(client)
    leg = _event(client)["legs"][0]
    # A short reach keeps the test quick: the router's horizon grows with the leg, and a
    # twelve-mile beat would be minutes rather than the tenth of a mile this needs.
    posted = client.post(
        f"/v1/legs/{leg['id']}/courses",
        json={
            "kind": "verified",
            "source_quote": "Leave the bank to port",
            "marks": [
                {"name": "Start", "latitude": 48.5, "longitude": -122.9, "position": 0},
                {"name": "Finish", "latitude": 48.5, "longitude": -122.87, "position": 1},
            ],
        },
    )
    assert posted.status_code == 201, posted.text
    course = posted.json()
    # The fixture's own polar is off this breeze by design (the fixed-track test says so), so a
    # one-row table is planted: a beam reach at six knots, a route the engine can find.
    reach = client.post(
        f"/v1/boats/{boat['id']}/polar-sets",
        json={
            "name": "Beam reach",
            "source": "planted for the routed-plan test",
            "confidence": "measured",
            "points": [
                # Two rows of true wind, because the table is interpolated in it: one row has
                # nothing to interpolate between and reads as no speed at all.
                {"twa_deg": twa, "tws_knots": tws, "speed_knots": speed}
                for twa, speed in (
                    (0.0, 4.5),
                    (30.0, 5.0),
                    (60.0, 5.5),
                    (90.0, 6.0),
                    (120.0, 5.5),
                    (150.0, 5.0),
                    (180.0, 4.5),
                )
                for tws in (4.0, 8.0)
            ],
        },
    )
    assert reach.status_code == 201, reach.text
    body = _plan_body(course["id"], boat["id"], reach.json()["id"])
    body["route"] = True
    body["conditions"] = {
        "wind_from_deg": 270.0,
        "wind_knots": 6.0,
        "current_set_deg": 90.0,
        "current_drift_knots": 0.1,
    }

    fallback = client.post(f"/v1/legs/{leg['id']}/plans", json=body)
    assert fallback.status_code == 200, fallback.text
    plan = fallback.json()
    assert "the frontier did not reach" in plan["warnings"][0]
    assert "straight lines" in plan["warnings"][0]
    assert "straight lines" in plan["legs"][0]["warnings"][0]
    assert plan["legs"][0]["points"] == []
    # The fallback chords cross land here, so the plan is a gap and no file is written.
    exported = client.post(f"/v1/legs/{leg['id']}/plans/gpx", json=body)
    assert exported.status_code == 409
    assert "gap on leg 1" in exported.json()["detail"]


def test_a_second_plan_in_a_minute_is_a_429_naming_the_setting() -> None:
    """One address gets one plan a minute, and the refusal names the setting and the wait."""
    application = create_app(
        Settings(environment="test", plan_requests_per_minute=1), url="sqlite:///:memory:"
    )
    with TestClient(application) as client:
        boat = _boat(client)
        leg = _event(client)["legs"][0]
        course = _course(client, leg["id"])
        polars = _seeded(client, boat["id"])
        body = _plan_body(course["id"], boat["id"], polars["id"])

        first = client.post(f"/v1/legs/{leg['id']}/plans", json=body)
        refused = client.post(f"/v1/legs/{leg['id']}/plans", json=body)

    assert first.status_code == 200, first.text
    assert refused.status_code == 429
    assert "PLAN_REQUESTS_PER_MINUTE is 1" in refused.json()["detail"]
    assert "retry-after" in {name.lower() for name in refused.headers}


def test_a_course_past_the_job_size_is_a_422_naming_the_setting() -> None:
    """A course larger than the job size is refused before it is searched, with its count."""
    application = create_app(
        Settings(environment="test", plan_max_marks=2), url="sqlite:///:memory:"
    )
    with TestClient(application) as client:
        boat = _boat(client)
        leg = _event(client)["legs"][0]
        posted = client.post(
            f"/v1/legs/{leg['id']}/courses",
            json={
                "kind": "verified",
                "source_quote": "Leave the bank to port",
                "marks": [
                    {"name": "Start", "latitude": 48.5, "longitude": -122.9, "position": 0},
                    {"name": "Middle", "latitude": 48.55, "longitude": -122.85, "position": 1},
                    {"name": "Finish", "latitude": 48.6, "longitude": -122.8, "position": 2},
                ],
            },
        )
        assert posted.status_code == 201, posted.text
        polars = _seeded(client, boat["id"])

        refused = client.post(
            f"/v1/legs/{leg['id']}/plans",
            json=_plan_body(posted.json()["id"], boat["id"], polars["id"]),
        )

    assert refused.status_code == 422
    assert "PLAN_MAX_MARKS is 2" in refused.json()["detail"]


def test_the_exports_refuse_what_the_plan_refuses(client: TestClient) -> None:
    """The 404 and the 409 cannot differ between JSON and a file."""
    boat = _boat(client)
    other = _boat(client, "Selkie", hull="Olson 30")
    leg = _event(client)["legs"][0]
    course = _course(client, leg["id"])
    polars = _seeded(client, boat["id"])
    foreign = _seeded(client, other["id"])
    body = _plan_body(course["id"], boat["id"], polars["id"])

    assert client.post("/v1/legs/9999/plans/gpx", json=body).status_code == 404
    assert (
        client.post(
            f"/v1/legs/{leg['id']}/plans.csv",
            json=_plan_body(course["id"], boat["id"], foreign["id"]),
        ).status_code
        == 409
    )
    # A table naming a sail the boat lacks is no longer a refusal (SCRUM-976): the file and the
    # JSON both carry the warning instead.
    body["crossover"] = [
        {
            "sail": "Code zero",
            "twa_min": 0.0,
            "twa_max": 180.0,
            "tws_min": 0.0,
            "tws_max": 60.0,
            "factor": 1.0,
        }
    ]
    accepted = client.post(f"/v1/legs/{leg['id']}/plans/gpx", json=body)
    assert accepted.status_code == 200, accepted.text
    assert "which is not in the boat's inventory" in accepted.text


def _pdf_text(response: httpx.Response) -> str:
    """The words on every page of a rendered plan, whitespace collapsed."""
    reader = PdfReader(io.BytesIO(response.content))
    return " ".join(" ".join((page.extract_text() or "").split()) for page in reader.pages)


def test_the_printed_plan_carries_the_margin_the_request_used(client: TestClient) -> None:
    """A crew must see whether a sail change was suppressed by the threshold they chose."""
    boat = _boat(client)
    leg = _event(client)["legs"][0]
    course = _course(client, leg["id"])
    polars = _seeded(client, boat["id"])
    body = _plan_body(course["id"], boat["id"], polars["id"])
    body["change_margin"] = 0.075

    response = client.post(f"/v1/legs/{leg['id']}/plans.pdf", json=body)
    assert response.status_code == 200, response.text
    assert response.headers["content-type"] == "application/pdf"
    assert response.content.startswith(b"%PDF")
    assert f'filename="plan-leg-{leg["id"]}.pdf"' in response.headers["content-disposition"]

    text = _pdf_text(response)
    assert "change margin 7.5%" in text
    assert "7.5% — printed as used" in text


def test_the_printed_plan_names_its_course_polar_and_sources(client: TestClient) -> None:
    """Every number on the sheet names where it came from; the seed says it is not a measurement."""
    boat = _boat(client)
    leg = _event(client)["legs"][0]
    course = _course(client, leg["id"])
    polars = _seeded(client, boat["id"])
    body = _plan_body(course["id"], boat["id"], polars["id"])

    plan = client.post(f"/v1/legs/{leg['id']}/plans", json=body).json()
    text = _pdf_text(client.post(f"/v1/legs/{leg['id']}/plans.pdf", json=body))

    assert "Margaret II" in text
    assert "Day one" in text
    assert "J/120 generic" in text
    assert "NOT a measurement" in text
    assert "entered by hand" in text
    assert "Sources and times" in text
    for waypoint in (plan["legs"][0]["from_waypoint"], plan["legs"][0]["to_waypoint"]):
        assert waypoint in text


def test_the_printed_plan_shows_a_flagged_leg(client: TestClient) -> None:
    """The tack warning is on the paper, in the cockpit note and in the plan's warning list."""
    boat = _boat(client)
    leg = _event(client)["legs"][0]
    # Due east into wind from the east: TWA near zero, which no keelboat holds.
    course = client.post(
        f"/v1/legs/{leg['id']}/courses",
        json={
            "kind": "verified",
            # Water, not the island the first draft named (SCRUM-1107).
            "marks": [
                {"name": "Start", "latitude": 48.3, "longitude": -123.05, "position": 0},
                {"name": "East mark", "latitude": 48.3, "longitude": -123.01, "position": 1},
            ],
        },
    ).json()
    polars = _seeded(client, boat["id"])
    body = _plan_body(course["id"], boat["id"], polars["id"])

    plan = client.post(f"/v1/legs/{leg['id']}/plans", json=body).json()
    assert plan["legs"][0]["outside_range"] is True, "the fixture leg is meant to be off the table"

    text = _pdf_text(client.post(f"/v1/legs/{leg['id']}/plans.pdf", json=body))
    assert "this leg is flagged" in text
    assert "leg 1" in text


def test_every_gpx_waypoint_name_is_short_ascii(client: TestClient) -> None:
    """No device profile is built, so the conservative shape is enforced where it is written."""
    boat = _boat(client)
    leg = _event(client)["legs"][0]
    course = _course(client, leg["id"])
    polars = _seeded(client, boat["id"])
    body = _plan_body(course["id"], boat["id"], polars["id"])

    document = ElementTree.fromstring(_exported(client, leg["id"], body, "/gpx").text)
    names = [
        element.text
        for element in document.findall(f"{{{GPX_NAMESPACE}}}wpt/{{{GPX_NAMESPACE}}}name")
    ]
    assert names
    assert all(name is not None and re.fullmatch(r"[A-Za-z0-9_]{1,8}", name) for name in names)


def test_the_gpx_refuses_a_course_past_the_documented_limit(client: TestClient) -> None:
    """A plotter that silently lost a mark would be worse than one that never got the file."""
    boat = _boat(client)
    leg = _event(client)["legs"][0]
    polars = _seeded(client, boat["id"])
    marks = [
        {
            "name": f"Mark {index}",
            # A short step along the water corridor, so the walk reads water under every leg
            # and the test is about the plotter's limit, not about land (SCRUM-1107).
            "latitude": 48.3 + index * 0.0002,
            "longitude": -123.05 + index * 0.0002,
            "position": index,
        }
        for index in range(MAX_GPX_WAYPOINTS + 1)
    ]
    course = client.post(
        f"/v1/legs/{leg['id']}/courses", json={"kind": "verified", "marks": marks}
    ).json()
    body = _plan_body(course["id"], boat["id"], polars["id"])

    refused = client.post(f"/v1/legs/{leg['id']}/plans/gpx", json=body)
    assert refused.status_code == 422
    assert str(MAX_GPX_WAYPOINTS) in refused.json()["detail"]
    assert str(MAX_GPX_WAYPOINTS + 1) in refused.json()["detail"]
    # The plan itself and the paper still work: the limit is the plotter's, not the planner's.
    assert client.post(f"/v1/legs/{leg['id']}/plans", json=body).status_code == 200
    assert client.post(f"/v1/legs/{leg['id']}/plans.pdf", json=body).status_code == 200


def _conditions_query(**overrides: object) -> dict[str, object]:
    """One conditions request: the reference weekend, at the point the recording covers."""
    return {
        "latitude": 48.53,
        "longitude": -122.95,
        "start": "2026-11-07T10:00:00Z",
        "end": "2026-11-08T18:00:00Z",
        **overrides,
    }


def test_conditions_come_back_with_their_source_mode_age_and_resolution(
    weather_client: TestClient,
) -> None:
    """The whole point of the ticket: no number without where it came from and how old it is."""
    response = weather_client.get("/v1/conditions", params=_conditions_query())
    assert response.status_code == 200, response.text
    body = response.json()

    assert body["wind"]["mode"] == "archived"
    assert body["wind"]["source"] == "NOAA HRRR (3 km) via Open-Meteo"
    assert body["wind"]["resolution_km"] == 3.0
    assert body["wind"]["model_run_at"] is None
    assert body["wind"]["retrieved_at"].startswith("2026-12-05T21:30")
    assert body["wind"]["age_hours"] == 0
    assert len(body["wind"]["samples"]) == 48
    assert body["wind"]["samples"][0]["from_deg"] == 192.0
    assert "not an observation" in body["wind"]["detail"]

    assert body["waves"] is not None
    assert body["waves"]["samples"][0]["height_m"] == 0.0
    assert any("land cell with no sea point" in warning for warning in body["warnings"])

    assert body["current"]["mode"] == "prediction"
    assert len(body["current"]["stations"]) == 2
    assert len(body["current"]["samples"]) == 33
    assert body["tide"]["station"] == "9449880"
    assert body["tide"]["station_name"] == "Friday Harbor"
    assert body["tide"]["samples"][0]["height_m"] == pytest.approx(2.057, abs=0.001)
    assert body["tide"]["samples"][0]["datum"] == "MLLW"
    assert any("does not publish its model run" in item for item in body["warnings"])


def test_a_conditions_window_the_recording_does_not_cover_is_refused(
    weather_client: TestClient,
) -> None:
    """Offline, the answer is the recording's window, not the nearest data it happens to hold."""
    response = weather_client.get(
        "/v1/conditions",
        params=_conditions_query(start="2026-10-01T10:00:00Z", end="2026-10-01T12:00:00Z"),
    )
    assert response.status_code == 422, response.text
    assert "offline recording" in response.json()["detail"]


def test_a_conditions_window_past_the_horizon_is_refused(weather_client: TestClient) -> None:
    response = weather_client.get(
        "/v1/conditions",
        params=_conditions_query(start="2027-01-20T10:00:00Z", end="2027-01-20T12:00:00Z"),
    )
    assert response.status_code == 422, response.text
    assert "forecast horizon" in response.json()["detail"]


def test_a_conditions_window_without_a_timezone_is_refused(weather_client: TestClient) -> None:
    response = weather_client.get(
        "/v1/conditions",
        params=_conditions_query(start="2026-11-07T10:00:00", end="2026-11-08T18:00:00"),
    )
    assert response.status_code == 422, response.text
    assert "timezone" in response.json()["detail"]


def test_a_plan_carries_the_provenance_of_fetched_conditions_to_its_sheet(
    weather_client: TestClient,
) -> None:
    """A plan built on an archived forecast says so, in the JSON and on the paper."""
    boat = _boat(weather_client)
    leg = _event(weather_client)["legs"][0]
    course = _course(weather_client, leg["id"])
    polars = _seeded(weather_client, boat["id"])
    body = _plan_body(course["id"], boat["id"], polars["id"])
    body["conditions_source"] = {
        "source": "NOAA HRRR (3 km) via Open-Meteo",
        "mode": "archived",
        "retrieved_at": "2026-12-05T21:30:00Z",
        "resolution_km": 3.0,
        "detail": "an archived model forecast — a reconstruction, not an observation of the wind",
    }

    plan = weather_client.post(f"/v1/legs/{leg['id']}/plans", json=body).json()
    assert any(warning.startswith("conditions: NOAA HRRR") for warning in plan["warnings"])
    # No run time was posted, so the plan says the model gives none (SCRUM-1106).
    assert any("The model gives no data date." in warning for warning in plan["warnings"])

    text = _pdf_text(weather_client.post(f"/v1/legs/{leg['id']}/plans.pdf", json=body))
    assert "Source of the conditions: NOAA HRRR" in text
    assert "archived" in text
    assert "model resolution 3 km" in text
    assert "retrieved 2026-12-05T21:30:00Z" in text
    assert "gives no data date" in text
    assert "entered by hand" not in text
    assert "Conditions: NOAA HRRR" in text


def test_a_plan_names_the_models_data_date_when_the_source_gives_one(
    weather_client: TestClient,
) -> None:
    """The data date is the model's run, carried from the posted source to the plan (SCRUM-1106)."""
    boat = _boat(weather_client)
    leg = _event(weather_client)["legs"][0]
    course = _course(weather_client, leg["id"])
    polars = _seeded(weather_client, boat["id"])
    body = _plan_body(course["id"], boat["id"], polars["id"])
    body["conditions_source"] = {
        "source": "NOAA HRRR (3 km) via Open-Meteo",
        "mode": "archived",
        "retrieved_at": "2026-12-05T21:30:00Z",
        "model_run_at": "2026-12-05T18:00:00Z",
        "resolution_km": 3.0,
    }

    plan = weather_client.post(f"/v1/legs/{leg['id']}/plans", json=body).json()
    assert any("data date is 2026-12-05T18:00:00Z" in warning for warning in plan["warnings"])
    assert not any("gives no data date" in warning for warning in plan["warnings"])

    text = _pdf_text(weather_client.post(f"/v1/legs/{leg['id']}/plans.pdf", json=body))
    assert "data date 2026-12-05T18:00:00Z" in text
    assert "gives no data date" not in text


def test_a_plan_without_a_source_still_admits_the_conditions_were_typed(
    weather_client: TestClient,
) -> None:
    boat = _boat(weather_client)
    leg = _event(weather_client)["legs"][0]
    course = _course(weather_client, leg["id"])
    polars = _seeded(weather_client, boat["id"])
    body = _plan_body(course["id"], boat["id"], polars["id"])

    plan = weather_client.post(f"/v1/legs/{leg['id']}/plans", json=body).json()
    assert not any("retrieved" in warning for warning in plan["warnings"])
    text = _pdf_text(weather_client.post(f"/v1/legs/{leg['id']}/plans.pdf", json=body))
    assert "entered by hand" in text


def test_the_forecast_model_list_says_what_each_model_covers_and_how_old_it_is(
    weather_client: TestClient,
) -> None:
    """The crew can only choose from the planner's own models, so the list is that tuple."""
    response = weather_client.get("/v1/forecast-models")
    assert response.status_code == 200, response.text
    body = response.json()

    assert [model["id"] for model in body] == ["ncep_hrrr_conus", "ncep_gfs_seamless"]
    hrrr, gfs = body
    assert hrrr["label"] == "NOAA HRRR (3 km) via Open-Meteo"
    assert hrrr["resolution_km"] == 3.0
    assert hrrr["area"].startswith("CONUS")
    assert hrrr["update_hours"] == 1
    assert hrrr["forecast_horizon_hours"] == 384
    assert hrrr["archive_starts_on"] == "2018-01-01"
    assert gfs["resolution_km"] == 13.0
    assert gfs["update_hours"] == 6


def test_a_chosen_model_answers_the_conditions_request_and_says_it_was_chosen(
    weather_client: TestClient,
) -> None:
    """Asked by name, GFS answers alone: no fallback, and the provenance names the choice."""
    response = weather_client.get(
        "/v1/conditions", params=_conditions_query(model="ncep_gfs_seamless")
    )
    assert response.status_code == 200, response.text
    body = response.json()

    assert body["wind"]["source"] == "NOAA GFS (0.11°) via Open-Meteo"
    assert body["wind"]["resolution_km"] == 13.0
    assert "the crew chose this model" in body["wind"]["detail"]
    assert not any("fell back" in warning for warning in body["warnings"])


def test_an_unknown_model_on_the_conditions_route_is_refused_with_the_ones_it_knows(
    weather_client: TestClient,
) -> None:
    response = weather_client.get(
        "/v1/conditions", params=_conditions_query(model="ncep_nam_conus")
    )
    assert response.status_code == 422, response.text
    detail = response.json()["detail"]
    assert "ncep_nam_conus" in detail
    assert "ncep_hrrr_conus" in detail


def test_a_chosen_model_is_recorded_on_the_plan_its_files_and_its_saved_run(
    weather_client: TestClient,
) -> None:
    """The choice reaches the plan, the GPX description, the sheet and the frozen run."""
    boat = _boat(weather_client)
    leg = _event(weather_client)["legs"][0]
    course = _course(weather_client, leg["id"])
    polars = _seeded(weather_client, boat["id"])
    body = _plan_body(course["id"], boat["id"], polars["id"])
    body["conditions_source"] = {
        "source": "NOAA GFS (0.11°) via Open-Meteo",
        "mode": "archived",
        "retrieved_at": "2026-12-05T21:30:00Z",
        "resolution_km": 13.0,
        "detail": (
            "an archived model forecast — a reconstruction, not an observation of the wind; the "
            "crew chose this model rather than the planner's own chain"
        ),
        "model": "ncep_gfs_seamless",
    }

    plan = weather_client.post(f"/v1/legs/{leg['id']}/plans", json=body).json()
    assert any(
        warning.startswith("conditions: NOAA GFS") and "the crew chose this model" in warning
        for warning in plan["warnings"]
    )

    gpx = weather_client.post(f"/v1/legs/{leg['id']}/plans/gpx", json=body)
    assert "the crew chose this model" in gpx.text
    text = _pdf_text(weather_client.post(f"/v1/legs/{leg['id']}/plans.pdf", json=body))
    assert "the crew chose this model" in text

    saved = weather_client.post(
        f"/v1/legs/{leg['id']}/plans/saved", json={"name": "GFS plan", "request": body}
    )
    assert saved.status_code == 201, saved.text
    assert saved.json()["inputs"]["conditions_source"]["model"] == "ncep_gfs_seamless"


def test_the_conditions_endpoint_shows_waves_but_says_they_are_not_planned_with(
    wave_client: TestClient,
) -> None:
    response = wave_client.get("/v1/conditions", params=_conditions_query())
    assert response.status_code == 200, response.text
    body = response.json()

    assert body["waves"]["source"] == "NOAA GFS Wave (0.25°) via Open-Meteo"
    assert body["waves"]["mode"] == "archived"
    assert body["waves"]["resolution_km"] == 25.0
    assert body["waves"]["samples"] == [
        {
            "at": "2026-11-07T10:00:00Z",
            "height_m": 1.4,
            "period_s": 7.2,
            "direction_deg": 210.0,
        }
    ]
    assert any("shown for reference only" in warning for warning in body["warnings"])


def test_a_plan_walks_a_posted_series_leg_by_leg(weather_client: TestClient) -> None:
    """The hours in the payload are read where each leg starts, and the sheet says so."""
    boat = _boat(weather_client)
    leg = _event(weather_client)["legs"][0]
    polars = _seeded(weather_client, boat["id"])
    course = weather_client.post(
        f"/v1/legs/{leg['id']}/courses",
        json={
            "kind": "verified",
            # Water, not the island the first draft named (SCRUM-1107).
            "marks": [
                {"name": "Start", "latitude": 48.3, "longitude": -123.05, "position": 0},
                {"name": "Peapod Rocks", "latitude": 48.35, "longitude": -123.0, "position": 1},
                {"name": "Finish", "latitude": 48.33, "longitude": -122.97, "position": 2},
            ],
        },
    ).json()
    body = _plan_body(course["id"], boat["id"], polars["id"])
    body["conditions_source"] = {
        "source": "NOAA HRRR (3 km) via Open-Meteo",
        "mode": "archived",
        "retrieved_at": "2026-12-05T21:30:00Z",
        "resolution_km": 3.0,
    }
    body["conditions_series"] = {
        # An hour apart, so a half-hour leg still lands past the first sample: the point is that
        # each leg reads its own moment (SCRUM-1103, SCRUM-1107).
        "wind": [
            {"at": "2026-11-07T16:00:00Z", "from_deg": 90.0, "knots": 8.0},
            {"at": "2026-11-07T17:00:00Z", "from_deg": 90.0, "knots": 20.0},
        ],
        "current": [
            {"at": "2026-11-07T16:00:00Z", "set_deg": 0.0, "drift_knots": 0.2},
            {"at": "2026-11-07T17:00:00Z", "set_deg": 90.0, "drift_knots": 0.8},
        ],
    }

    plan = weather_client.post(f"/v1/legs/{leg['id']}/plans", json=body).json()
    assert len(plan["legs"]) == 2
    assert plan["legs"][0]["tws_knots"] == 8.0
    assert plan["legs"][1]["tws_knots"] > 8.0
    # The sampled direction and current travel with the leg, not only as TWS and TWA.
    assert plan["legs"][0]["wind_from_deg"] == 90.0
    assert plan["legs"][0]["current_set_deg"] == 0.0
    assert plan["legs"][0]["current_drift_knots"] == 0.2
    assert plan["legs"][1]["current_drift_knots"] > 0.2
    assert any("Each leg is sampled from the series" in warning for warning in plan["warnings"])

    text = _pdf_text(weather_client.post(f"/v1/legs/{leg['id']}/plans.pdf", json=body))
    assert "read from that series at the boat's own place and time" in text


def test_a_plan_series_without_a_timezone_is_refused(weather_client: TestClient) -> None:
    """A series time without a zone cannot be compared with a leg, so it is refused up front."""
    boat = _boat(weather_client)
    leg = _event(weather_client)["legs"][0]
    course = _course(weather_client, leg["id"])
    polars = _seeded(weather_client, boat["id"])
    body = _plan_body(course["id"], boat["id"], polars["id"])
    body["conditions_series"] = {
        "wind": [{"at": "2026-11-07T16:00:00", "from_deg": 90.0, "knots": 8.0}],
        "current": [{"at": "2026-11-07T16:00:00", "set_deg": 0.0, "drift_knots": 0.0}],
    }

    response = weather_client.post(f"/v1/legs/{leg['id']}/plans", json=body)
    assert response.status_code == 422, response.text
    assert "series times must carry a timezone" in response.text


def test_a_plan_series_must_name_its_source(weather_client: TestClient) -> None:
    """A series from nowhere would print as hand-entered, which is the gap this feature closes."""
    boat = _boat(weather_client)
    leg = _event(weather_client)["legs"][0]
    course = _course(weather_client, leg["id"])
    polars = _seeded(weather_client, boat["id"])
    body = _plan_body(course["id"], boat["id"], polars["id"])
    body["conditions_series"] = {
        "wind": [{"at": "2026-11-07T16:00:00Z", "from_deg": 90.0, "knots": 8.0}],
        "current": [{"at": "2026-11-07T16:00:00Z", "set_deg": 0.0, "drift_knots": 0.5}],
    }

    response = weather_client.post(f"/v1/legs/{leg['id']}/plans", json=body)
    assert response.status_code == 422, response.text
    assert "must travel with conditions_source" in response.text


def test_a_plan_with_no_current_station_in_range_runs_with_zero_drift(
    no_current_client: TestClient,
) -> None:
    """SCRUM-1368: no current station is a warning and zero drift, and wind still plans."""
    boat = _boat(no_current_client)
    leg = _event(no_current_client)["legs"][0]
    response = no_current_client.post(
        f"/v1/legs/{leg['id']}/courses",
        json={
            "kind": "verified",
            "marks": [
                {"name": "Start", "latitude": 48.3, "longitude": -123.05, "position": 0},
                {"name": "Finish", "latitude": 48.31, "longitude": -123.0, "position": 1},
            ],
        },
    )
    assert response.status_code == 201, response.text
    course = response.json()
    polars = _seeded(no_current_client, boat["id"])
    body = _plan_body(course["id"], boat["id"], polars["id"])
    body.pop("conditions")

    response = no_current_client.post(f"/v1/legs/{leg['id']}/plans", json=body)
    assert response.status_code == 200, response.text
    plan = response.json()
    assert all(leg_plan["current_drift_knots"] == 0.0 for leg_plan in plan["legs"])
    assert all(leg_plan["current_set_deg"] == 0.0 for leg_plan in plan["legs"])
    warning = next(w for w in plan["warnings"] if w.startswith("Water current data"))
    assert warning == (
        "Water current data is not available for this area. No water current station is within "
        "20 nm of this course. The plan uses wind and wave data only and assumes zero drift. "
        "Water depth data is not available for this area, so shallow water is not warned."
    )
    # Wind still decides whether a plan can run: the same plan with no wind source is refused.
    assert any("conditions: NOAA HRRR" in w for w in plan["warnings"])


def test_the_no_current_warning_leaves_the_depth_sentence_off_inside_a_depth_box() -> None:
    """Inside a depth box the depth is checked, so the warning ends at zero drift (SCRUM-1368)."""

    class _Covered:
        source = "a depth grid for the tests"
        draft_m = 2.0
        required_m = 6.0

        def covers(self, latitude: float, longitude: float) -> bool:
            return True

        def shallow(self, latitude: float, longitude: float) -> float | None:
            return 10.0

    inside = no_current_warning([("A", 48.5, -122.9), ("B", 48.52, -122.9)], _Covered())
    assert inside.endswith("assumes zero drift.")
    assert "Water depth data" not in inside

    outside = no_current_warning([("A", 48.5, -122.9), ("B", 48.52, -122.9)], None)
    assert outside.endswith("so shallow water is not warned.")


def test_a_plan_without_conditions_reads_the_series_itself(weather_client: TestClient) -> None:
    """SCRUM-891: a start is enough; the API reads the wind and current the plan walks."""
    boat = _boat(weather_client)
    leg = _event(weather_client)["legs"][0]
    course = _course(weather_client, leg["id"])
    polars = _seeded(weather_client, boat["id"])
    body = _plan_body(course["id"], boat["id"], polars["id"])
    body.pop("conditions")

    response = weather_client.post(f"/v1/legs/{leg['id']}/plans", json=body)
    assert response.status_code == 200, response.text
    plan = response.json()
    assert plan["distance_nm"] > 0
    assert any("conditions: NOAA HRRR" in warning for warning in plan["warnings"])
    assert any("sampled from the series" in warning for warning in plan["warnings"])

    saved = weather_client.post(
        f"/v1/legs/{leg['id']}/plans/saved", json={"name": "Sampled", "request": body}
    )
    assert saved.status_code == 201, saved.text
    inputs = saved.json()["inputs"]
    assert inputs["conditions_source"]["source"].startswith("NOAA HRRR")
    assert inputs["conditions"]["wind_knots"] > 0


def test_a_plan_without_conditions_names_the_window_it_could_not_reach(
    weather_client: TestClient,
) -> None:
    """A source that holds no weather for the date refuses in its own words, not a guess."""
    boat = _boat(weather_client)
    leg = _event(weather_client)["legs"][0]
    course = _course(weather_client, leg["id"])
    polars = _seeded(weather_client, boat["id"])
    body = _plan_body(course["id"], boat["id"], polars["id"])
    body.pop("conditions")
    body["starts_at"] = "2026-12-09T16:00:00+00:00"

    response = weather_client.post(f"/v1/legs/{leg['id']}/plans", json=body)
    assert response.status_code == 422
    assert "the offline recording covers" in response.json()["detail"]


def test_the_plan_window_is_sized_from_the_course() -> None:
    """The hours a plan asks for reach its last mark, and never run past a day."""
    short = plan_window(datetime(2026, 11, 7, 16, tzinfo=UTC), [("A", 48.5, -122.9)])
    assert short[1] - short[0] == timedelta(hours=3)

    far = plan_window(
        datetime(2026, 11, 7, 16, tzinfo=UTC),
        [("A", 48.0, -122.9), ("B", 49.5, -122.9)],
    )
    assert far[1] - far[0] == timedelta(hours=24)


def test_a_plan_without_conditions_and_without_a_source_is_refused() -> None:
    """An API with no weather source says so, rather than inventing a wind."""
    with pytest.raises(ConditionsError, match="no weather source"):
        sampled_conditions(PlanIn(**_plan_body(1, 1, 1)), [("A", 48.5, -122.9)], None)


def test_the_sampled_plan_reads_the_wind_at_its_probes() -> None:
    """SCRUM-1082: a plan that fetches its own conditions reads the wind around each leg."""
    service = ConditionsService(RecordedSource(FIXTURES))
    marks = [("A", 48.5, -122.9), ("B", 48.55, -122.9)]

    series, _, _, places, readings = sampled_conditions(
        PlanIn(**_plan_body(1, 1, 1)), marks, service
    )

    assert places is not None
    assert readings.missing == 0
    # Five places a leg, and a one-leg course: the first is the mark the report already answered.
    assert len(readings.probes) == 5
    assert (readings.probes[0].latitude, readings.probes[0].longitude) == (48.5, -122.9)
    assert readings.probes[0].samples == series.wind


class _Headland(RecordedSource):
    """The recording, with no wind anywhere east of the fixture's water."""

    def wind(
        self, model: str, latitude: float, longitude: float, start: date, end: date, mode: Mode
    ) -> object:
        if longitude > -121.99:
            raise ConditionsError("no wind over the headland")
        return super().wind(model, latitude, longitude, start, end, mode)


def test_a_probe_that_cannot_answer_is_counted_and_left_out() -> None:
    """One land cell must not refuse the course: the probe is dropped, and the count is kept."""
    at_start = (WindSample(at=datetime(2026, 11, 7, 16, tzinfo=UTC), from_deg=0.0, knots=10.0),)
    marks = [("A", 48.0, -122.0), ("B", 48.0, -121.95)]
    service = ConditionsService(
        _Headland(FIXTURES), clock=lambda: datetime(2026, 12, 5, 21, 30, tzinfo=UTC)
    )

    readings = _probe_readings(
        service,
        marks,
        at_start,
        datetime(2026, 11, 7, 16, tzinfo=UTC),
        datetime(2026, 11, 7, 19, tzinfo=UTC),
        None,
    )

    # The gun's own series answers its probe, so a one-probe field is still a real reading.
    assert readings.probes[0].samples is at_start
    assert len(readings.probes) == 1
    assert readings.missing == 4


def _probe_wind(from_deg: float, knots: float) -> Wind:
    """One probe's answer, with the provenance a real fetch would carry."""
    return Wind(
        provenance=Provenance(
            source="NOAA HRRR",
            mode="forecast",
            detail="a test probe",
            resolution_km=3.0,
            retrieved_at=datetime(2026, 12, 5, 21, 30, tzinfo=UTC),
        ),
        samples=(
            WindSample(at=datetime(2026, 11, 7, 16, tzinfo=UTC), from_deg=from_deg, knots=knots),
        ),
    )


def test_a_plan_reads_the_probes_it_fetched_and_holds_what_was_posted() -> None:
    """The four fields a plan can hand the router, and which one each set of inputs gets."""
    at = datetime(2026, 11, 7, 16, tzinfo=UTC)
    series = conditions_series(
        [WindSample(at=at, from_deg=90.0, knots=8.0)],
        [CurrentSample(at=at, set_deg=0.0, drift_knots=0.5)],
    )
    held = ConditionsIn(
        wind_from_deg=90.0, wind_knots=8.0, current_set_deg=0.0, current_drift_knots=0.5
    )
    empty = PlaceCurrent(places=(), radius_nm=20.0)
    readings = ProbeReadings(
        probes=(
            WindProbe(latitude=48.5, longitude=-122.9, samples=_probe_wind(90.0, 8.0).samples),
        ),
        missing=2,
    )

    pressed = Conditions(
        wind_from_deg=90.0, wind_knots=8.0, current_set_deg=0.0, current_drift_knots=0.5
    )
    assert isinstance(plan_field(pressed, None, None, held), HeldField)
    assert isinstance(plan_field(series, empty, None, held), PlaceField)
    assert isinstance(plan_field(series, None, None, held), SeriesField)

    probes = plan_field(series, empty, readings, held)
    assert isinstance(probes, ProbeField)
    assert probes.missing == 2
    assert probes.held.wind_knots == 8.0


class _SpentQuota(RecordedSource):
    """The recording, asked once too often: the upstream says when it opens again."""

    def wind(
        self, model: str, latitude: float, longitude: float, start: date, end: date, mode: Mode
    ) -> object:
        raise QuotaExceededError("hip", reset_at=datetime(2026, 12, 10, 6, tzinfo=UTC))


@pytest.fixture()
def spent_client() -> Iterator[TestClient]:
    application = create_app(
        Settings(environment="test"),
        url="sqlite:///:memory:",
        conditions=ConditionsService(_SpentQuota(FIXTURES)),
    )
    with TestClient(application) as client:
        yield client
    application.state.session_factory.kw["bind"].dispose()


def test_a_plan_whose_fetch_is_over_quota_is_refused_with_the_reset(
    spent_client: TestClient,
) -> None:
    """A spent upstream quota is a named 503, not a plan without wind."""
    boat = _boat(spent_client)
    leg = _event(spent_client)["legs"][0]
    course = _course(spent_client, leg["id"])
    polars = _seeded(spent_client, boat["id"])
    body = _plan_body(course["id"], boat["id"], polars["id"])
    body.pop("conditions")

    response = spent_client.post(f"/v1/legs/{leg['id']}/plans", json=body)
    assert response.status_code == 503
    assert "request limit reached" in response.json()["detail"]
    assert "resets at" in response.json()["detail"]


def test_a_series_without_the_reading_at_the_start_is_refused(weather_client: TestClient) -> None:
    """The two posted forms stay consistent: a series is a series of readings, not a set alone."""
    boat = _boat(weather_client)
    leg = _event(weather_client)["legs"][0]
    course = _course(weather_client, leg["id"])
    polars = _seeded(weather_client, boat["id"])
    body = _plan_body(course["id"], boat["id"], polars["id"])
    body.pop("conditions")
    body["conditions_series"] = {
        "wind": [{"at": "2026-11-07T16:00:00Z", "from_deg": 90.0, "knots": 12.0}],
        "current": [{"at": "2026-11-07T16:00:00Z", "set_deg": 0.0, "drift_knots": 0.4}],
    }
    body["conditions_source"] = {
        "source": "NOAA HRRR (3 km) via Open-Meteo",
        "mode": "archived",
        "retrieved_at": "2026-12-05T21:30:00Z",
    }

    response = weather_client.post(f"/v1/legs/{leg['id']}/plans", json=body)
    assert response.status_code == 422
    assert "needs the reading at the start" in response.json()["detail"]


def test_the_sample_polar_downloads_as_a_csv(client: TestClient) -> None:
    """SCRUM-968: a crew with no table of its own gets one the importer accepts."""
    response = client.get("/v1/polar-sets/sample")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert "polar-sample.csv" in response.headers["content-disposition"]
    assert response.text.startswith("TWA,6,10,14")


def test_the_sample_polar_imports_as_it_downloads(client: TestClient) -> None:
    """SCRUM-1013: the file the card offers is the file the importer takes, with no edit."""
    sample = client.get("/v1/polar-sets/sample")
    boat = _boat(client)

    imported = client.post(
        f"/v1/boats/{boat['id']}/polar-sets/import",
        json={
            "name": "Sample table",
            "format": "csv",
            "data": sample.text,
            "source": "polar-sample.csv",
            "confidence": "generic",
            "header_row": 0,
            "twa_column": 0,
        },
    )

    assert imported.status_code == 201, imported.text
    assert imported.json()["points"], "the sample's grid was read"


def test_a_polar_keeps_its_source_and_the_day_it_was_loaded(client: TestClient) -> None:
    """SCRUM-1040: the line the crew types is stored, and the table says when it arrived."""
    boat = _boat(client)

    imported = client.post(
        f"/v1/boats/{boat['id']}/polar-sets/import",
        json={
            "name": "Crew table",
            "format": "csv",
            "data": "TWA,6,10,14\n40,4.00,5.00,6.00\n90,5.00,6.00,7.00\n",
            "source": "the sailmaker's measurement run, November 2026",
            "confidence": "measured",
        },
    )

    assert imported.status_code == 201, imported.text
    assert imported.json()["source"] == "the sailmaker's measurement run, November 2026"
    assert imported.json()["imported_at"]
    listed = client.get(f"/v1/boats/{boat['id']}/polar-sets").json()
    assert listed[0]["source"] == "the sailmaker's measurement run, November 2026"


def test_a_polar_with_no_source_reads_as_source_not_given(client: TestClient) -> None:
    """SCRUM-1040: an empty line is accepted, and the plan's CSV says nobody gave one."""
    boat = _boat(client)
    imported = client.post(
        f"/v1/boats/{boat['id']}/polar-sets/import",
        json={
            "name": "Crew table",
            "format": "csv",
            "data": "TWA,6,10,14\n40,4.00,5.00,6.00\n90,5.00,6.00,7.00\n",
            "source": "",
            "confidence": "measured",
        },
    )
    assert imported.status_code == 201, imported.text
    assert imported.json()["source"] == ""

    leg = _event(client)["legs"][0]
    course = _course(client, leg["id"])
    body = _plan_body(course["id"], boat["id"], imported.json()["id"])
    rows = _exported(client, leg["id"], body, ".csv").text.splitlines()

    assert rows[-1].startswith("# polar: Crew table, source: source not given")


def test_two_boats_of_one_class_and_name_both_stay_and_are_dated(client: TestClient) -> None:
    """A crew copying a boat keeps both rows, and the saved date tells them apart (SCRUM-966)."""
    j120 = boat_type_id(client)
    first = client.post("/v1/boats", json={"name": "Margaret II", "boat_type_id": j120})
    second = client.post("/v1/boats", json={"name": "Margaret II", "boat_type_id": j120})
    assert first.status_code == 201 and second.status_code == 201
    assert first.json()["id"] != second.json()["id"]
    rows = [boat for boat in client.get("/v1/boats").json() if boat["name"] == "Margaret II"]
    assert len(rows) == 2
    assert all(row["created_at"] for row in rows)


def test_a_hull_with_no_polar_cannot_be_planned_and_the_refusal_names_it(
    client: TestClient,
) -> None:
    """A type with no table is refused by name, never planned on another hull (SCRUM-1092)."""
    boat = _boat(client)
    leg = _event(client)["legs"][0]
    course = _course(client, leg["id"])
    polars = _seeded(client, boat["id"])
    with client.app.state.session_factory() as session:  # type: ignore[attr-defined]
        hull = BoatType(name="Cape Dory 25", source="a hull nobody uploaded a table for")
        session.add(hull)
        session.flush()
        session.add(BoatProfile.create("Cape Dory 25", boat_type_id=hull.id, type_name=hull.name))
        session.commit()
    hull_less = next(row for row in client.get("/v1/boats").json() if row["type"] == "Cape Dory 25")

    refused = client.post(
        f"/v1/legs/{leg['id']}/plans",
        json=_plan_body(course["id"], hull_less["id"], polars["id"]),
    )

    assert refused.status_code == 409
    assert refused.json()["detail"] == (
        "The type Cape Dory 25 has no polar, so Cape Dory 25 cannot be planned: load a table for "
        "the type in Boat and polar, or choose a boat of a type that has one."
    )
