"""The SI/NOR import contract and the confirmation gate, end to end through the JSON API."""

from __future__ import annotations

import copy
import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.config import Settings
from app.main import create_app
from app.models import CourseIntake
from tests.support import upload_generic_polar

FIXTURE = Path(__file__).resolve().parents[3] / "fixtures" / "intake" / "winter-vashon-2026.json"


@pytest.fixture
def client() -> Iterator[TestClient]:
    application = create_app(Settings(environment="test"), url="sqlite:///:memory:")
    with TestClient(application) as client:
        yield client
    application.state.session_factory.kw["bind"].dispose()


def _document() -> dict[str, Any]:
    """A minimal valid document whose geometry is printed, so the checks can run."""
    return {
        "schema_version": "1.0",
        "event": {
            "name": "Round the County 2025",
            "organizer": "Example Yacht Club",
            "venue": "San Juan Islands",
            "dates": ["2025-11-08"],
            "time_zone": "America/Los_Angeles",
        },
        "divisions": [
            {
                "name": "Division 1",
                "rating_system": "PHRF",
                "start_time_local": "09:07",
                "course_id": "day-one",
            }
        ],
        "start_line": {
            "description": "Between the committee boat and a buoy",
            "ends": [
                {"name": "Committee boat", "lat": 48.6, "lon": -122.9},
                {"name": "Start buoy", "lat": 48.61, "lon": -122.89},
            ],
            "source": "SI 7.1",
        },
        "courses": [
            {
                "id": "day-one",
                "description": "North around the island",
                "selected_by": "fixed",
                "legs": [
                    {
                        "order": 1,
                        "mark": "Turn Point",
                        "lat": 48.7,
                        "lon": -122.95,
                        "rounding": "port",
                        "source": "SI 8.2 leg 1: leave Turn Point to port",
                    },
                    {
                        "order": 2,
                        "mark": "Allen Shoal",
                        "lat": 48.75,
                        "lon": -122.9,
                        "rounding": "starboard",
                        "source": "SI 8.2 leg 2: leave Allen Shoal to starboard",
                    },
                ],
            }
        ],
        "finish_line": {
            "description": "Off the harbour entrance",
            "ends": [{"name": "Finish buoy", "lat": 48.6, "lon": -122.85}],
            "source": "SI 9.1",
        },
        "restricted_areas": [],
        "time_limits": {"finish_deadline_local": "18:00", "other": "", "source": "SI 14"},
        "routing_rules": [],
        "conflicts": [],
        "unanswered": [],
    }


def _leg(client: TestClient) -> int:
    response = client.post(
        "/v1/events",
        json={
            "name": "Round the County 2025",
            "starts_on": "2025-11-08",
            "time_zone": "America/Los_Angeles",
            "legs": [{"number": 1, "name": "Day one"}],
        },
    )
    assert response.status_code == 201, response.text
    return int(response.json()["legs"][0]["id"])


def _import(
    client: TestClient, leg_id: int, document: dict[str, Any], course_id: str | None = None
) -> httpx.Response:
    body: dict[str, Any] = {"document": document}
    if course_id is not None:
        body["course_id"] = course_id
    response: httpx.Response = client.post(f"/v1/legs/{leg_id}/courses/import", json=body)
    return response


def _seeded_polar(client: TestClient, boat_id: int) -> int:
    return int(upload_generic_polar(client, boat_id)["id"])


def _plan(client: TestClient, leg_id: int, course_id: int) -> httpx.Response:
    boat = __import__("tests.boat_helpers", fromlist=["add_boat"]).add_boat(client, "Margaret II")
    polars = _seeded_polar(client, boat["id"])
    response: httpx.Response = client.post(
        f"/v1/legs/{leg_id}/plans",
        json={
            "course_id": course_id,
            "boat_id": boat["id"],
            "polar_set_id": polars,
            "starts_at": "2025-11-08T16:00:00+00:00",
            "conditions": {
                "wind_from_deg": 90.0,
                "wind_knots": 12.0,
                "current_set_deg": 0.0,
                "current_drift_knots": 0.5,
            },
        },
    )
    return response


def test_a_document_imports_its_positioned_marks_with_their_quotes(client: TestClient) -> None:
    leg_id = _leg(client)
    response = _import(client, leg_id, _document())
    assert response.status_code == 201, response.text
    body = response.json()

    assert body["course"]["kind"] == "official"
    assert body["course"]["version"] == 1
    assert [mark["name"] for mark in body["course"]["marks"]] == ["Turn Point", "Allen Shoal"]
    assert body["course"]["marks"][0]["source_quote"].startswith("SI 8.2 leg 1")
    assert [mark["name"] for mark in body["marks"]] == ["Turn Point", "Allen Shoal"]
    assert body["marks"][1]["source_quote"].startswith("SI 8.2 leg 2")
    assert body["unplaced"] == []
    assert body["checks"] == []


def test_the_imported_document_is_kept_verbatim(client: TestClient) -> None:
    leg_id = _leg(client)
    document = _document()
    imported = _import(client, leg_id, document).json()

    with client.app.state.session_factory() as session:  # type: ignore[attr-defined]
        row = session.scalar(
            select(CourseIntake).where(CourseIntake.course_id == imported["course"]["id"])
        )
    assert row is not None
    assert row.course_ref == "day-one"
    assert row.document["start_line"]["source"] == "SI 7.1"
    assert row.document["courses"][0]["legs"][1]["mark"] == "Allen Shoal"
    # The posted object was not rewritten in place.
    assert document == _document()


def test_an_unknown_schema_version_is_refused(client: TestClient) -> None:
    document = _document()
    document["schema_version"] = "2.0"
    response = _import(client, _leg(client), document)
    assert response.status_code == 422, response.text
    assert "schema_version" in response.text


def test_an_unknown_key_is_refused_not_ignored(client: TestClient) -> None:
    document = _document()
    document["guessed_position"] = {"lat": 48.6, "lon": -122.9}
    response = _import(client, _leg(client), document)
    assert response.status_code == 422, response.text
    assert "guessed_position" in response.text


def test_a_swapped_latitude_is_refused_before_anything_is_stored(client: TestClient) -> None:
    document = _document()
    document["courses"][0]["legs"][0]["lat"] = -122.95
    leg_id = _leg(client)
    response = _import(client, leg_id, document)
    assert response.status_code == 422, response.text
    assert "legs" in response.text and "lat" in response.text
    assert client.get(f"/v1/legs/{leg_id}/courses").json() == []


def test_a_point_far_from_the_start_line_is_refused_with_its_distance(
    client: TestClient,
) -> None:
    document = _document()
    document["courses"][0]["legs"][1]["lat"] = 45.0
    response = _import(client, _leg(client), document)
    assert response.status_code == 422, response.text
    assert "nm from the start line" in response.json()["detail"]
    assert "Allen Shoal" in response.json()["detail"]


def test_a_duplicate_mark_name_is_refused(client: TestClient) -> None:
    document = _document()
    document["courses"][0]["legs"][1]["mark"] = "Turn Point"
    response = _import(client, _leg(client), document)
    assert response.status_code == 422, response.text
    assert "appears more than once" in response.json()["detail"]


def test_a_signal_course_with_no_legs_is_refused(client: TestClient) -> None:
    document = _document()
    document["courses"][0]["selected_by"] = "signal"
    document["courses"][0]["legs"] = []
    response = _import(client, _leg(client), document)
    assert response.status_code == 422, response.text
    assert "chosen by signal" in response.json()["detail"]


def test_a_document_with_no_course_is_refused(client: TestClient) -> None:
    document = _document()
    document["courses"] = []
    document["divisions"] = []
    response = _import(client, _leg(client), document)
    assert response.status_code == 422, response.text
    assert "no course to import" in response.json()["detail"]


def test_a_named_course_is_chosen_and_its_legs_renumbered(client: TestClient) -> None:
    document = _document()
    document["courses"].append(
        {
            "id": "day-two",
            "description": "South around the island",
            "selected_by": "fixed",
            "legs": [
                {
                    "order": 1,
                    "mark": "South mark",
                    "lat": 48.5,
                    "lon": -122.8,
                    "rounding": "port",
                    "source": "SI 8.3",
                }
            ],
        }
    )
    first = _document()["courses"][0]
    first["legs"] = list(reversed(first["legs"]))
    first["legs"][0]["order"] = 2
    first["legs"][1]["order"] = 1
    document["courses"][0] = first

    response = _import(client, _leg(client), document, course_id="day-one")
    assert response.status_code == 201, response.text
    body = response.json()
    assert [mark["name"] for mark in body["course"]["marks"]] == ["Turn Point", "Allen Shoal"]
    assert [mark["position"] for mark in body["course"]["marks"]] == [0, 1]


def test_a_signal_course_with_marks_carries_its_check(client: TestClient) -> None:
    document = _document()
    document["courses"][0]["selected_by"] = "signal"
    body = _import(client, _leg(client), document).json()
    assert any("chosen by signal" in check for check in body["checks"])


def test_an_unknown_course_or_division_course_is_refused(client: TestClient) -> None:
    leg_id = _leg(client)
    wrong_course = _import(client, leg_id, _document(), course_id="day-two")
    assert wrong_course.status_code == 422, wrong_course.text
    assert "day-two" in wrong_course.json()["detail"]

    document = _document()
    document["divisions"][0]["course_id"] = "day-two"
    wrong_division = _import(client, leg_id, document)
    assert wrong_division.status_code == 422, wrong_division.text
    assert "divisions[0].course_id" in wrong_division.json()["detail"]


def test_importing_onto_an_unknown_leg_is_a_404(client: TestClient) -> None:
    assert _import(client, 999, _document()).status_code == 404


def test_unplaced_marks_are_reported_not_guessed(client: TestClient) -> None:
    document = _document()
    document["courses"][0]["legs"][1]["lat"] = None
    document["courses"][0]["legs"][1]["lon"] = None
    body = _import(client, _leg(client), document).json()

    assert [mark["name"] for mark in body["course"]["marks"]] == ["Turn Point"]
    assert body["unplaced"] == ["Allen Shoal"]
    assert body["marks"][1]["latitude"] is None
    assert body["marks"][1]["source_quote"].startswith("SI 8.2 leg 2")
    assert "must be placed on the chart" in body["checks"][0]


def test_a_document_with_no_coordinates_says_the_venue_check_did_not_run(
    client: TestClient,
) -> None:
    document = _document()
    for end in document["start_line"]["ends"] + document["finish_line"]["ends"]:
        end["lat"] = end["lon"] = None
    for leg in document["courses"][0]["legs"]:
        leg["lat"] = leg["lon"] = None
    body = _import(client, _leg(client), document).json()

    assert body["course"]["marks"] == []
    assert body["unplaced"] == ["Turn Point", "Allen Shoal"]
    assert any("venue check could not run" in check for check in body["checks"])


def test_confirming_requires_every_mark_placed_named_and_rounded(client: TestClient) -> None:
    leg_id = _leg(client)
    course_id = _import(client, leg_id, _document()).json()["course"]["id"]
    marks = [
        {"name": "Turn Point", "latitude": 48.7, "longitude": -122.95, "rounding": "port"},
        {"name": "Allen Shoal", "latitude": 48.75, "longitude": -122.9, "rounding": "starboard"},
    ]

    unrounded = client.post(
        f"/v1/courses/{course_id}/confirm",
        json={"marks": [{**marks[0], "rounding": None}, marks[1]]},
    )
    assert unrounded.status_code == 422, unrounded.text
    assert "marks[0].rounding" in unrounded.json()["detail"]

    duplicate = client.post(
        f"/v1/courses/{course_id}/confirm",
        json={"marks": [marks[0], {**marks[1], "name": "turn point"}]},
    )
    assert duplicate.status_code == 422, duplicate.text
    assert "more than once" in duplicate.json()["detail"]

    blank = client.post(
        f"/v1/courses/{course_id}/confirm",
        json={"marks": [{**marks[0], "name": "   "}, marks[1]]},
    )
    assert blank.status_code == 422, blank.text
    assert "needs a name" in blank.json()["detail"]

    too_few = client.post(f"/v1/courses/{course_id}/confirm", json={"marks": [marks[0]]})
    assert too_few.status_code == 422, too_few.text


def test_confirming_a_manual_official_course_has_no_quotes_to_copy(client: TestClient) -> None:
    leg_id = _leg(client)
    course = client.post(
        f"/v1/legs/{leg_id}/courses",
        json={
            "kind": "official",
            "marks": [
                {"name": "A", "latitude": 48.5, "longitude": -122.9},
                {"name": "B", "latitude": 48.6, "longitude": -122.8},
            ],
        },
    ).json()
    confirmed = client.post(
        f"/v1/courses/{course['id']}/confirm",
        json={
            "marks": [
                {"name": "A", "latitude": 48.5, "longitude": -122.9, "rounding": "port"},
                {"name": "B", "latitude": 48.6, "longitude": -122.8, "rounding": "port"},
            ]
        },
    )
    assert confirmed.status_code == 201, confirmed.text
    assert [mark["source_quote"] for mark in confirmed.json()["marks"]] == [None, None]


def test_confirming_creates_a_verified_version_and_leaves_the_import_alone(
    client: TestClient,
) -> None:
    leg_id = _leg(client)
    imported = _import(client, leg_id, _document()).json()
    course_id = imported["course"]["id"]
    marks = [
        {"name": "Turn Point", "latitude": 48.7, "longitude": -122.95, "rounding": "port"},
        {"name": "Allen Shoal", "latitude": 48.75, "longitude": -122.9, "rounding": "starboard"},
    ]

    confirmed = client.post(f"/v1/courses/{course_id}/confirm", json={"marks": marks})
    assert confirmed.status_code == 201, confirmed.text
    body = confirmed.json()
    assert body["kind"] == "verified"
    assert body["version"] == 2
    assert body["marks"][1]["source_quote"].startswith("SI 8.2 leg 2")

    courses = client.get(f"/v1/legs/{leg_id}/courses").json()
    original = next(course for course in courses if course["id"] == course_id)
    assert original["kind"] == "official" and original["version"] == 1
    assert original["marks"][0]["source_quote"].startswith("SI 8.2 leg 1")

    assert _plan(client, leg_id, course_id).status_code == 409
    planned = _plan(client, leg_id, body["id"])
    assert planned.status_code == 200, planned.text


def test_confirming_keeps_the_note_each_mark_carries(client: TestClient) -> None:
    leg_id = _leg(client)
    imported = _import(client, leg_id, _document()).json()
    marks = [
        {
            "name": "Turn Point",
            "latitude": 48.7,
            "longitude": -122.95,
            "rounding": "port",
            "note": "tide rips here",
        },
        {
            "name": "Allen Shoal",
            "latitude": 48.75,
            "longitude": -122.9,
            "rounding": "starboard",
            "note": "leave to starboard",
        },
    ]

    confirmed = client.post(f"/v1/courses/{imported['course']['id']}/confirm", json={"marks": marks})
    assert confirmed.status_code == 201, confirmed.text
    assert [mark["note"] for mark in confirmed.json()["marks"]] == [
        "tide rips here",
        "leave to starboard",
    ]

    listed = client.get(f"/v1/legs/{leg_id}/courses").json()
    restored = next(course for course in listed if course["id"] == confirmed.json()["id"])
    assert [mark["note"] for mark in restored["marks"]] == ["tide rips here", "leave to starboard"]
    # The import itself carries no note, so the original keeps none.
    original = next(course for course in listed if course["id"] == imported["course"]["id"])
    assert all(mark["note"] is None for mark in original["marks"])


def test_only_an_imported_course_is_confirmed(client: TestClient) -> None:
    assert (
        client.post(
            "/v1/courses/999/confirm",
            json={
                "marks": [
                    {"name": "A", "latitude": 48.5, "longitude": -122.9, "rounding": "port"},
                    {"name": "B", "latitude": 48.6, "longitude": -122.8, "rounding": "port"},
                ]
            },
        ).status_code
        == 404
    )

    leg_id = _leg(client)
    verified = client.post(
        f"/v1/legs/{leg_id}/courses",
        json={
            "kind": "verified",
            "marks": [
                {"name": "A", "latitude": 48.5, "longitude": -122.9},
                {"name": "B", "latitude": 48.6, "longitude": -122.8},
            ],
        },
    ).json()
    again = client.post(
        f"/v1/courses/{verified['id']}/confirm",
        json={
            "marks": [
                {"name": "A", "latitude": 48.5, "longitude": -122.9, "rounding": "port"},
                {"name": "B", "latitude": 48.6, "longitude": -122.8, "rounding": "port"},
            ]
        },
    )
    assert again.status_code == 409, again.text
    assert "already verified" in again.json()["detail"]


def test_the_winter_vashon_fixture_imports_then_confirms_once_positions_are_placed(
    client: TestClient,
) -> None:
    """The SI prints no positions: import unplaced, then confirm the crew's own points."""
    document = json.loads(FIXTURE.read_text())
    leg_id = _leg(client)
    imported = _import(client, leg_id, document)
    assert imported.status_code == 201, imported.text
    body = imported.json()

    assert body["course"]["marks"] == []
    assert body["unplaced"] == ["Allen Shoal limiting mark"]
    assert any("venue check could not run" in check for check in body["checks"])

    placed = [
        {"name": "Start", "latitude": 47.2805, "longitude": -122.4415, "rounding": "port"},
        {
            "name": "Allen Shoal limiting mark",
            "latitude": 47.4,
            "longitude": -122.5,
            "rounding": "starboard",
        },
        {"name": "Finish", "latitude": 47.29, "longitude": -122.43, "rounding": "none"},
    ]
    confirmed = client.post(f"/v1/courses/{body['course']['id']}/confirm", json={"marks": placed})
    assert confirmed.status_code == 201, confirmed.text
    marks = confirmed.json()["marks"]
    assert [mark["name"] for mark in marks] == [
        "Start",
        "Allen Shoal limiting mark",
        "Finish",
    ]
    assert marks[1]["rounding"] == "starboard"
    assert marks[1]["source_quote"].startswith("SI 7.1.1.4")


def test_the_fixture_course_keeps_its_divisions_and_restrictions() -> None:
    """The committed fixture stays the document it was read from, not a test-shaped stub."""
    document = copy.deepcopy(json.loads(FIXTURE.read_text()))
    assert document["schema_version"] == "1.0"
    assert {division["course_id"] for division in document["divisions"]} == {"winter-vashon"}
    assert len(document["restricted_areas"]) == 3
    assert document["time_limits"]["other"] == "13 hours from the boat's own start."
    assert document["courses"][0]["legs"][0]["rounding"] == "starboard"
