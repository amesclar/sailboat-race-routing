"""`POST /v1/legs/<leg>/validation` and `/v1/legs/<leg>/routes/gpx`.

The polygons are the synthetic fixture committed beside this file: the tests prove the route
answers about them, not that anything here is on a chart.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

from app import chart_data
from app.config import Settings
from app.exports import MAX_ROUTE_POINTS
from app.gpxcheck import check_gpx
from app.main import create_app

OBSTACLES = Path(__file__).parent / "fixtures" / "obstacles.json"

# Through the synthetic shoal, and clear of it: the two answers the route has to tell apart.
ACROSS_THE_SHOAL = [
    {"latitude": 48.51, "longitude": -122.85},
    {"latitude": 48.55, "longitude": -122.85},
]
# North of Peapod Rocks, which the course says to leave to starboard: 0.012 NM off the mark.
CLEAR_OF_EVERYTHING = [
    {"latitude": 48.6002, "longitude": -122.85},
    {"latitude": 48.6002, "longitude": -122.75},
]

# The start line at 48.49 with the course north of it, as `_course` below draws it.
START_LINE = {
    "ends": [
        {"latitude": 48.49, "longitude": -122.91},
        {"latitude": 48.49, "longitude": -122.89},
    ]
}


@pytest.fixture
def client() -> Iterator[TestClient]:
    """An application on an in-memory database, with no polygon file unless a test sets one."""
    application = create_app(Settings(environment="test"), url="sqlite:///:memory:")
    with TestClient(application) as client:
        yield client
    application.state.session_factory.kw["bind"].dispose()


def _leg(client: TestClient) -> dict[str, Any]:
    """One leg of one event, which is all a course needs to hang from."""
    response = client.post(
        "/v1/events",
        json={
            "name": "Round the County 2026",
            "starts_on": "2026-11-07",
            "time_zone": "America/Los_Angeles",
            "legs": [{"number": 1, "name": "Day one"}],
        },
    )
    assert response.status_code == 201, response.text
    leg: dict[str, Any] = dict(response.json()["legs"][0])
    return leg


def _course(client: TestClient, leg_id: int, kind: str = "verified") -> dict[str, Any]:
    """A course whose second mark must be left to starboard, and whose first has no stated side."""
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
    course: dict[str, Any] = dict(response.json())
    return course


def _validation(client: TestClient, leg_id: int, course_id: int, **extra: object) -> httpx.Response:
    """Post a validation body, with the route and course the test cares about."""
    body = {
        "course_id": course_id,
        "positions": CLEAR_OF_EVERYTHING,
        **extra,
    }
    response: httpx.Response = client.post(f"/v1/legs/{leg_id}/validation", json=body)
    return response


def test_a_route_across_the_synthetic_shoal_is_blocked_and_located(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The blocking finding names the polygon and carries the position the map marks."""
    monkeypatch.setenv("CONSTRAINTS_PATH", str(OBSTACLES))
    leg = _leg(client)
    course = _course(client, leg["id"])

    response = _validation(client, leg["id"], course["id"], positions=ACROSS_THE_SHOAL)

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["ok"] is False
    # The shoal first, then the mark this route leaves five miles astern: both blocking.
    assert [finding["code"] for finding in body["blocking"]] == [
        "crosses_shoal",
        "mark_not_rounded",
    ]
    finding = body["blocking"][0]
    assert finding["level"] == "blocking"
    assert finding["subject"] == "Synthetic shoal"
    assert 48.515 <= finding["latitude"] <= 48.54
    # The bundled chart data and the grid are checked too, so the source names all of them and
    # the operator's file is the one this test is about.
    assert "synthetic polygons" in body["checked_against"]["source"]
    assert body["positions"] == 2


def test_the_bundled_chart_data_blocks_a_route_across_a_real_shoreline(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """No setting needed: the recorded OpenStreetMap shoreline is land the check will not cross.

    This is SCRUM-658's acceptance test. The land grid is switched off so the finding can only be
    the polygon's: a 1 km cell over Alcatraz is land too, and the point is that the chart adapter
    answers without anyone configuring a polygon file.
    """
    monkeypatch.delenv("CONSTRAINTS_PATH", raising=False)
    monkeypatch.delenv("CHART_DIR", raising=False)
    monkeypatch.setenv("LAND_MASK_PATH", str(tmp_path / "no-grid.bin.z"))
    leg = _leg(client)
    course = _course(client, leg["id"])
    chart = chart_data.load()
    assert chart is not None
    island = max(
        (obstacle for obstacle in chart.obstacles if obstacle.kind == "land"),
        key=lambda obstacle: len(obstacle.ring),
    )
    south, west, north, east = island.bbox
    middle = (west + east) / 2
    positions = [
        {"latitude": south - 0.002, "longitude": middle},
        {"latitude": north + 0.002, "longitude": middle},
    ]

    body = _validation(client, leg["id"], course["id"], positions=positions).json()

    crossings = [finding for finding in body["blocking"] if finding["code"] == "crosses_land"]
    assert crossings, body
    assert crossings[0]["subject"].startswith("OpenStreetMap")
    assert "OpenStreetMap" in body["checked_against"]["source"]
    assert "NOAA ENC" in body["checked_against"]["source"]


def test_each_finding_names_the_route_point_nearest_it(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The row starts with the mark it is about, so five rows of one sentence can be told apart.

    This is SCRUM-908's acceptance: every row names a waypoint, and the point named is the one on
    the route nearest the finding, not simply the first.
    """
    monkeypatch.setenv("CONSTRAINTS_PATH", str(OBSTACLES))
    leg = _leg(client)
    course = _course(client, leg["id"])
    positions = [
        {"latitude": 48.5, "longitude": -122.85},
        {"latitude": 48.53, "longitude": -122.85},
        {"latitude": 48.6, "longitude": -122.85},
    ]

    body = _validation(client, leg["id"], course["id"], positions=positions).json()

    findings = body["blocking"] + body["warnings"]
    assert findings
    assert {finding["waypoint"] for finding in findings} <= {"WP01", "WP02", "WP03"}
    shoal = next(finding for finding in findings if finding["code"] == "crosses_shoal")
    assert shoal["waypoint"] == "WP02"


def test_each_finding_is_anchored_to_its_object(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A leg finding is anchored to the leg, and a rounding finding to the mark (SCRUM-1421)."""
    monkeypatch.setenv("CONSTRAINTS_PATH", str(OBSTACLES))
    leg = _leg(client)
    course = _course(client, leg["id"])

    body = _validation(client, leg["id"], course["id"], positions=ACROSS_THE_SHOAL).json()

    findings = body["blocking"]
    shoal = next(finding for finding in findings if finding["code"] == "crosses_shoal")
    assert shoal["anchor"] == {"kind": "leg", "id": "1"}
    missed = next(finding for finding in findings if finding["code"] == "mark_not_rounded")
    assert missed["anchor"] == {"kind": "mark", "id": "2"}


def test_a_waypoint_inside_a_restricted_area_is_anchored_to_the_waypoint(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """A waypoint-level finding names the waypoint's own id, not a leg or a mark (SCRUM-1421)."""
    monkeypatch.setenv("CONSTRAINTS_PATH", str(OBSTACLES))
    monkeypatch.setenv("LAND_MASK_PATH", str(tmp_path / "no-grid.bin.z"))
    leg = _leg(client)
    course = _course(client, leg["id"])

    body = _validation(
        client,
        leg["id"],
        course["id"],
        waypoints=[
            {
                "id": "WP04",
                "latitude": 48.58,
                "longitude": -122.82,
                "kind": "user",
                "order": 3,
                "user_moved": True,
            }
        ],
    ).json()

    inside = next(
        finding
        for finding in body["blocking"] + body["warnings"]
        if finding["code"] == "enters_restricted_area"
    )
    assert inside["anchor"] == {"kind": "waypoint", "id": "WP04"}
    assert inside["message"] == "waypoint WP04 lies inside a restricted area at Synthetic range"
    assert inside["level"] == "blocking"


def test_a_clean_route_carries_no_finding(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Rounded correctly, clear of the polygons: nothing blocking, and no rounding warning.

    The land grid is switched off for this one on purpose: the route rounds a real rock inside
    ninety metres, and a 1 km cell over a rock is land, so leaving the grid on would test the
    grid's resolution instead of the polygons this test is about.
    """
    monkeypatch.setenv("CONSTRAINTS_PATH", str(OBSTACLES))
    monkeypatch.setenv("LAND_MASK_PATH", str(tmp_path / "no-grid.bin.z"))
    leg = _leg(client)
    course = _course(client, leg["id"])

    body = _validation(client, leg["id"], course["id"]).json()

    assert body["ok"] is True
    assert body["blocking"] == []
    assert body["warnings"] == []
    assert body["checked_against"] is not None


def test_the_review_line_names_a_mark_by_its_number(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """A side the chart disagrees with is one review line, naming the mark as `WP02`.

    The owner's finding (SCRUM-969): a warning that read `North mark` says nothing on a course of
    twenty marks, and the files already number them (SCRUM-1031). The line does not block, and it
    is one line for every mark it names (SCRUM-1033).
    """
    monkeypatch.setenv("CONSTRAINTS_PATH", str(OBSTACLES))
    monkeypatch.setenv("LAND_MASK_PATH", str(tmp_path / "no-grid.bin.z"))
    leg = _leg(client)
    response = client.post(
        f"/v1/legs/{leg['id']}/courses",
        json={
            "kind": "verified",
            "marks": [
                {"name": "Start", "latitude": 48.5, "longitude": -122.9, "position": 0},
                {
                    "name": "Peapod Rocks",
                    "latitude": 48.6,
                    "longitude": -122.8,
                    "rounding": "port",
                    "position": 1,
                },
            ],
        },
    )
    assert response.status_code == 201, response.text
    course = response.json()

    body = _validation(client, leg["id"], course["id"]).json()

    review = next(
        finding for finding in body["warnings"] if finding["code"] == "rounding_side_mismatch"
    )
    assert review["message"] == "Please review WP02 — the rounding side does not match the chart"
    assert body["ok"] is True


def test_marks_with_no_side_cost_no_warning(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """A course whose marks state no side is silent: most marks carry none (SCRUM-1033)."""
    monkeypatch.setenv("CONSTRAINTS_PATH", str(OBSTACLES))
    monkeypatch.setenv("LAND_MASK_PATH", str(tmp_path / "no-grid.bin.z"))
    leg = _leg(client)
    first, second = CLEAR_OF_EVERYTHING
    response = client.post(
        f"/v1/legs/{leg['id']}/courses",
        json={
            "kind": "verified",
            "marks": [
                {
                    "name": "North mark",
                    "latitude": first["latitude"],
                    "longitude": first["longitude"],
                    "position": 0,
                },
                {
                    "name": "West mark",
                    "latitude": second["latitude"],
                    "longitude": second["longitude"],
                    "position": 1,
                },
            ],
        },
    )
    assert response.status_code == 201, response.text
    course = response.json()

    body = _validation(client, leg["id"], course["id"]).json()

    assert body["ok"] is True
    assert body["warnings"] == []


def test_without_a_polygon_file_land_is_still_checked_by_the_grid(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The grid answers for land; shoals and ranges say plainly that they were not read."""
    monkeypatch.delenv("CONSTRAINTS_PATH", raising=False)
    monkeypatch.setenv("CHART_DIR", str(tmp_path / "no-charts"))
    leg = _leg(client)
    course = _course(client, leg["id"])

    body = _validation(client, leg["id"], course["id"]).json()

    assert body["checked_against"]["source"].startswith("GLOBE v1.0")
    codes = [finding["code"] for finding in body["warnings"]]
    assert codes == ["shoals_not_checked"]
    assert "no obstacle file is configured" in body["warnings"][0]["message"]


def test_with_no_grid_and_no_file_the_answer_says_land_was_not_checked(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """`null` plus a warning: a caller can tell 'checked and clean' from 'not checked'."""
    monkeypatch.delenv("CONSTRAINTS_PATH", raising=False)
    monkeypatch.setenv("CHART_DIR", str(tmp_path / "no-charts"))
    monkeypatch.setenv("LAND_MASK_PATH", str(tmp_path / "gone.bin.z"))
    leg = _leg(client)
    course = _course(client, leg["id"])

    body = _validation(client, leg["id"], course["id"]).json()

    assert body["checked_against"] is None
    codes = [finding["code"] for finding in body["warnings"]]
    assert codes == ["land_not_checked"]
    assert "land and shoal boundaries were not checked" in body["warnings"][0]["message"]


def test_an_unusable_chart_recording_is_a_503_naming_it(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """A recording that cannot be parsed is a deployment fault, and the answer says which file."""
    monkeypatch.setenv("CHART_DIR", str(tmp_path))
    (tmp_path / "venue.geojson").write_text("{", encoding="utf-8")
    leg = _leg(client)
    course = _course(client, leg["id"])

    response = _validation(client, leg["id"], course["id"])

    assert response.status_code == 503
    assert "the chart data cannot be used" in response.json()["detail"]


def test_an_unusable_polygon_file_is_a_503_naming_the_field(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """An operator's broken file is a deployment fault, and the message says which field."""
    broken = tmp_path / "obstacles.json"
    broken.write_text(
        json.dumps({"source": "x", "retrieved_at": "2026-12-06T00:00:00Z"}), encoding="utf-8"
    )
    monkeypatch.setenv("CONSTRAINTS_PATH", str(broken))
    leg = _leg(client)
    course = _course(client, leg["id"])

    response = _validation(client, leg["id"], course["id"])

    assert response.status_code == 503, response.text
    assert "non-empty obstacles list" in response.json()["detail"]


def test_an_unknown_leg_is_a_404(client: TestClient) -> None:
    """The route checks the leg before anything else, like every other route under /v1."""
    assert _validation(client, 999, 1).status_code == 404


def test_an_unconfirmed_course_is_a_409(client: TestClient) -> None:
    """A route checked against a course nobody confirmed is a guess with a chart position."""
    leg = _leg(client)
    course = _course(client, leg["id"], kind="official")

    response = _validation(client, leg["id"], course["id"])

    assert response.status_code == 409, response.text
    assert "not confirmed" in response.json()["detail"]


def test_a_route_with_one_position_is_refused_before_the_check_runs(client: TestClient) -> None:
    """One point has no segment to check, and the contract says so at the edge."""
    leg = _leg(client)
    course = _course(client, leg["id"])

    response = _validation(
        client, leg["id"], course["id"], positions=[{"latitude": 48.5, "longitude": -122.9}]
    )

    assert response.status_code == 422, response.text


def test_a_position_outside_the_world_is_refused(client: TestClient) -> None:
    """Pydantic refuses it, so the engine never sees a coordinate that cannot exist."""
    leg = _leg(client)
    course = _course(client, leg["id"])

    response = _validation(
        client,
        leg["id"],
        course["id"],
        positions=[
            {"latitude": 95.0, "longitude": -122.9},
            {"latitude": 48.5, "longitude": -122.9},
        ],
    )

    assert response.status_code == 422, response.text


def test_a_start_line_crossed_backwards_is_blocking(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The line is judged against the course's first mark, which is north of it."""
    monkeypatch.setenv("CONSTRAINTS_PATH", str(OBSTACLES))
    leg = _leg(client)
    course = _course(client, leg["id"])

    body = _validation(
        client,
        leg["id"],
        course["id"],
        positions=[
            {"latitude": 48.52, "longitude": -122.90},
            {"latitude": 48.48, "longitude": -122.90},
        ],
        start_line=START_LINE,
    ).json()

    codes = [finding["code"] for finding in body["blocking"]]
    assert "line_crossed_backwards" in codes
    line = body["blocking"][codes.index("line_crossed_backwards")]
    assert line["subject"] == "start line"
    assert line["anchor"] == {"kind": "leg", "id": "1"}


def test_a_mark_on_the_line_is_a_422_not_a_guess(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The course's first mark sits on the line, so the racing side cannot be decided."""
    monkeypatch.setenv("CONSTRAINTS_PATH", str(OBSTACLES))
    leg = _leg(client)
    course = _course(client, leg["id"])

    response = _validation(
        client,
        leg["id"],
        course["id"],
        start_line={
            "ends": [
                {"latitude": 48.5, "longitude": -122.91},
                {"latitude": 48.5, "longitude": -122.89},
            ]
        },
    )

    assert response.status_code == 422, response.text
    assert "lies on the line itself" in response.json()["detail"]


def test_the_route_is_exported_as_gpx_that_passes_the_schema(client: TestClient) -> None:
    """The optimised route is a track through its points, with the course still shown."""
    leg = _leg(client)
    course = _course(client, leg["id"])

    response = client.post(
        f"/v1/legs/{leg['id']}/routes/gpx",
        json={"course_id": course["id"], "positions": CLEAR_OF_EVERYTHING, "name": "Sunday route"},
    )

    assert response.status_code == 200, response.text
    assert response.headers["content-type"].startswith("application/gpx+xml")
    assert "route-leg-" in response.headers["content-disposition"]
    check_gpx(response.text)
    assert "<name>Sunday route - Round the County 2026</name>" in response.text
    assert response.text.count("<trkpt ") == 2
    assert response.text.count("<wpt ") == 2
    assert "not the course the SI published" in response.text


def test_a_route_too_long_to_plot_is_refused_with_the_count(client: TestClient) -> None:
    """The renderer's limit comes back as a 422 naming it, not as a truncated file."""
    leg = _leg(client)
    course = _course(client, leg["id"])
    positions = [{"latitude": 48.5, "longitude": -122.9}] * (MAX_ROUTE_POINTS + 1)

    response = client.post(
        f"/v1/legs/{leg['id']}/routes/gpx",
        json={"course_id": course["id"], "positions": positions},
    )

    assert response.status_code == 422, response.text
    assert f"at most {MAX_ROUTE_POINTS} points" in response.json()["detail"]


def test_the_route_export_refuses_an_unconfirmed_course(client: TestClient) -> None:
    """The same 409 as planning: nothing goes to a plotter off an unconfirmed course."""
    leg = _leg(client)
    course = _course(client, leg["id"], kind="official")

    response = client.post(
        f"/v1/legs/{leg['id']}/routes/gpx",
        json={"course_id": course["id"], "positions": CLEAR_OF_EVERYTHING},
    )

    assert response.status_code == 409, response.text


class _Uncovered:
    """A depth recording with no cells at all: the hole the pre-flight must name (SCRUM-944)."""

    source = "a depth recording with no cells for the tests"

    def covers(self, latitude: float, longitude: float) -> bool:
        return False


def test_the_preflight_names_a_leg_the_depth_recording_does_not_cover(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A gap is a warning with a place, and the route is still answered as planned."""
    leg = _leg(client)
    course = _course(client, leg["id"])
    monkeypatch.setattr("app.validation_api._depth", lambda: _Uncovered())

    response = _validation(client, leg["id"], course["id"])

    assert response.status_code == 200, response.text
    body = response.json()
    gaps = [finding for finding in body["warnings"] if finding["code"] == "depth_gap"]
    assert len(gaps) == 1
    gap = gaps[0]
    assert gap["level"] == "warning"
    assert gap["subject"] == "depth"
    assert gap["anchor"] == {"kind": "leg", "id": "1"}
    assert "leg 1" in gap["message"]
    assert gap["waypoint"] in {"WP01", "WP02"}
    # A gap never blocks: it is never in the blocking list, and the route is answered as usual.
    assert "depth_gap" not in [finding["code"] for finding in body["blocking"]]
    assert body["positions"] == 2
