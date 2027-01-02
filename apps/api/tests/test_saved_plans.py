"""A saved plan: the numbers frozen with the inputs they came from (SCRUM-839).

The schedule a crew keeps has to be the schedule they saw. These tests read the saved plan back,
export it after the boat it named is gone, and check that a rename moves nothing but the name.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from datetime import UTC, datetime
from typing import Any
from xml.etree import ElementTree

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.evaluate import Conditions, Plan, PlannedLeg, TrackPoint, evaluate
from app.exports import (
    ALTERNATE_DEPTH_WARNING,
    CSV_COLUMNS,
    GPX_NAMESPACE,
    PLAN_EXPORT_FORMAT,
    PLAN_EXPORT_MARKER,
    PLAN_EXPORT_NAMESPACE,
)
from app.gpxcheck import check_gpx
from app.main import create_app
from app.manoeuvres import Manoeuvre
from app.models import SavedPlan
from app.plan_schemas import SavedPlanDocument
from app.polars import PolarTable, generic_j120
from app.stored import plan_document, plan_from_document, sheet_source
from tests.support import fixed_weather, upload_generic_polar


@pytest.fixture
def client() -> Iterator[TestClient]:
    application = create_app(
        Settings(environment="test"),
        url="sqlite:///:memory:",
        conditions=fixed_weather(
            wind_from_deg=124.0, wind_knots=12.0, current_set_deg=15.0, current_drift_knots=0.5
        ),
    )
    with TestClient(application) as client:
        yield client
    application.state.session_factory.kw["bind"].dispose()


def _rig(client: TestClient) -> dict[str, Any]:
    """A leg, a boat with the seed polar, and a verified two-mark course on it."""
    boat = client.post(
        "/v1/boats",
        json={
            "name": "Margaret II",
            "boat_type_id": __import__(
                "tests.boat_helpers", fromlist=["boat_type_id"]
            ).boat_type_id(client, dims={"loa_m": 12.0, "beam_m": 3.6, "draft_m": 2.1}),
        },
    ).json()
    event = client.post(
        "/v1/events",
        json={
            "name": "Round the County 2026",
            "starts_on": "2026-11-07",
            "time_zone": "America/Los_Angeles",
            "legs": [{"number": 1, "name": "Day one"}, {"number": 2, "name": "Day two"}],
        },
    ).json()
    leg = event["legs"][0]
    course = client.post(
        f"/v1/legs/{leg['id']}/courses",
        json={
            # Water, not the island the first draft named: the plan now reads the land grid, and
            # a course drawn over San Juan Island is a gap (SCRUM-1107).
            "marks": [
                {"name": "Start", "latitude": 48.3, "longitude": -123.05, "position": 0},
                {
                    "name": "Peapod Rocks",
                    "latitude": 48.35,
                    "longitude": -123.0,
                    "rounding": "starboard",
                    "note": "leave to starboard",
                    "position": 1,
                },
            ],
        },
    ).json()
    polars = upload_generic_polar(client, boat["id"])
    return {"boat": boat, "event": event, "leg": leg, "course": course, "polars": polars}


def _body(rig: dict[str, Any]) -> dict[str, Any]:
    """A clean plan: wind 90° off a 34° leg, inside the seed polar's table."""
    return {
        "course_id": rig["course"]["id"],
        "boat_id": rig["boat"]["id"],
        "polar_set_id": rig["polars"]["id"],
        "starts_at": "2026-11-07T10:00:00Z",
    }


def _save(client: TestClient, rig: dict[str, Any], name: str = "Saturday") -> dict[str, Any]:
    response = client.post(
        f"/v1/legs/{rig['leg']['id']}/plans/saved",
        json={"name": name, "request": _body(rig)},
    )
    assert response.status_code == 201, response.text
    return dict(response.json())


def test_a_saved_plan_is_the_schedule_the_plan_route_returns(client: TestClient) -> None:
    rig = _rig(client)
    body = _body(rig)
    computed = client.post(f"/v1/legs/{rig['leg']['id']}/plans", json=body).json()

    saved = _save(client, rig)

    assert saved["name"] == "Saturday"
    assert saved["leg_id"] == rig["leg"]["id"]
    # The numbers are the ones the screen would have shown, not a second evaluation.
    assert saved["plan"]["distance_nm"] == computed["distance_nm"]
    assert saved["plan"]["duration_seconds"] == computed["duration_seconds"]
    assert saved["plan"]["arrived_at"] == computed["arrived_at"]
    assert saved["plan"]["warnings"] == computed["warnings"]
    for frozen, shown in zip(saved["plan"]["legs"], computed["legs"], strict=True):
        assert set(frozen) == set(shown) | {"points"}
        assert {key: frozen[key] for key in shown} == shown
        # The routed line is frozen with the plan too (SCRUM-1465).
        assert frozen["points"] == shown["points"]
        assert frozen["points"]
    assert saved["plan"]["legs"][0]["sail"] == computed["legs"][0]["sail"]


def test_the_inputs_snapshot_names_what_the_numbers_came_from(client: TestClient) -> None:
    rig = _rig(client)

    saved = _save(client, rig)

    inputs = saved["inputs"]
    assert inputs["pins"]["boat"]["name"] == "Margaret II"
    assert inputs["pins"]["boat"]["version"] == 1
    # The boat performance values and sails are frozen with the plan (SCRUM-1484).
    assert inputs["pins"]["boat"]["type"] == "J/120"
    assert inputs["pins"]["boat"]["draft_m"] == 2.13
    assert inputs["pins"]["boat"]["class_table"] == "J/120 class table"
    assert inputs["pins"]["boat"]["sails"] == [sail["name"] for sail in rig["boat"]["sails"]]
    assert inputs["pins"]["polars"]["name"] == rig["polars"]["name"]
    assert "kind" not in inputs["pins"]["course"]
    assert [mark["name"] for mark in inputs["marks"]] == ["Start", "Peapod Rocks"]
    assert inputs["marks"][1]["rounding"] == "starboard"
    # The mark's note is frozen with the plan's course (SCRUM-758).
    assert inputs["marks"][1]["note"] == "leave to starboard"
    assert inputs["marks"][0]["note"] is None
    assert inputs["course_name"] == "Day one"
    assert inputs["time_zone"] == "America/Los_Angeles"
    assert inputs["boat_dimensions"] == "LOA 12.09 m, beam 3.65 m, draft 2.13 m"
    assert inputs["change_margin"] == 0.02
    # The effective tuning values and the model version are pinned (SCRUM-1206).
    assert inputs["tuning"] == {
        "adjustment_factor": 1.0,
        "change_margin": 0.02,
        "sail_change_penalty_seconds": 90,
        "tack_gybe_penalty_seconds": 15,
    }
    assert inputs["planning_model_version"] == 4
    assert inputs["conditions"]["wind_from_deg"] == 124.0
    assert inputs["conditions_source"]["source"] == "NOAA HRRR (3 km) via Open-Meteo"
    assert inputs["conditions_source"]["mode"] == "archived"
    assert inputs["conditions_source"]["retrieved_at"] == "2026-12-05T21:30:00Z"
    # The request itself is kept: it is what reopening the form and the audit read.
    assert inputs["request"]["starts_at"].startswith("2026-11-07T10:00:00")
    # The plan always routes now: no route flag is stored or needed (SCRUM-1465).
    assert "route" not in inputs["request"]


def test_an_unnamed_plan_is_named_for_its_start(client: TestClient) -> None:
    rig = _rig(client)
    response = client.post(f"/v1/legs/{rig['leg']['id']}/plans/saved", json={"request": _body(rig)})

    assert response.status_code == 201, response.text
    assert response.json()["name"] == "Plan 2026-11-07 10:00 UTC"


def test_the_list_is_one_legs_plans_newest_first(client: TestClient) -> None:
    rig = _rig(client)
    first = _save(client, rig)
    second = _save(client, rig, "Sunday")

    listed = client.get(f"/v1/legs/{rig['leg']['id']}/plans/saved")
    assert listed.status_code == 200
    rows = listed.json()
    assert [row["id"] for row in rows] == [second["id"], first["id"]]
    assert rows[0]["name"] == "Sunday"
    assert rows[0]["legs"] == 1
    assert rows[0]["distance_nm"] == second["plan"]["distance_nm"]
    assert rows[0]["arrived_at"] == second["plan"]["arrived_at"]
    assert rows[0]["starts_at"].startswith("2026-11-07T10:00:00")
    # The other leg holds nothing, and an unknown leg is a 404 like every other route.
    assert client.get(f"/v1/legs/{rig['event']['legs'][1]['id']}/plans/saved").json() == []
    assert client.get("/v1/legs/9999/plans/saved").status_code == 404


def test_a_rename_moves_the_name_and_nothing_else(client: TestClient) -> None:
    rig = _rig(client)
    saved = _save(client, rig)

    renamed = client.patch(f"/v1/saved-plans/{saved['id']}", json={"name": "  Saturday 2  "})
    assert renamed.status_code == 200, renamed.text
    assert renamed.json()["name"] == "Saturday 2"
    assert renamed.json()["plan"] == saved["plan"]
    assert renamed.json()["inputs"] == saved["inputs"]

    # A name of nothing but spaces is refused rather than stored as an empty row.
    blank = client.patch(f"/v1/saved-plans/{saved['id']}", json={"name": "   "})
    assert blank.status_code == 422
    assert "cannot be blank" in blank.json()["detail"]
    assert client.patch("/v1/saved-plans/9999", json={"name": "x"}).status_code == 404


def test_deleting_removes_it_from_the_list_and_leaves_the_leg(client: TestClient) -> None:
    rig = _rig(client)
    saved = _save(client, rig)

    assert client.delete(f"/v1/saved-plans/{saved['id']}").status_code == 204

    assert client.get("/v1/saved-plans/9999").status_code == 404
    assert client.get(f"/v1/saved-plans/{saved['id']}").status_code == 404
    assert client.get(f"/v1/legs/{rig['leg']['id']}/plans/saved").json() == []
    # The course it was planned from is the crew's, not the plan's.
    courses = client.get(f"/v1/legs/{rig['leg']['id']}/courses").json()
    assert [course["id"] for course in courses] == [rig["course"]["id"]]
    assert client.delete("/v1/saved-plans/9999").status_code == 404


def test_a_saved_plan_exports_after_the_boat_it_named_is_gone(client: TestClient) -> None:
    """The export renders the stored numbers, so nothing it names has to still exist."""
    rig = _rig(client)
    saved = _save(client, rig)

    assert client.delete(f"/v1/boats/{rig['boat']['id']}").status_code == 204
    assert client.get(f"/v1/saved-plans/{saved['id']}").status_code == 200

    gpx = client.get(f"/v1/saved-plans/{saved['id']}/gpx")
    assert gpx.status_code == 200, gpx.text
    assert gpx.headers["content-type"].startswith("application/gpx+xml")
    assert "saved-plan-" in gpx.headers["content-disposition"]
    document = ElementTree.fromstring(gpx.text)
    assert len(document.findall(f"{{{GPX_NAMESPACE}}}wpt")) == 2
    description = document.find(f"{{{GPX_NAMESPACE}}}trk/{{{GPX_NAMESPACE}}}desc")
    assert description is not None and "Margaret II" in (description.text or "")

    csv = client.get(f"/v1/saved-plans/{saved['id']}/csv")
    assert csv.status_code == 200
    assert csv.headers["content-type"].startswith("text/csv")
    rows = csv.text.splitlines()
    assert rows[0].split(",") == list(CSV_COLUMNS)
    assert rows[1].split(",")[3] == "start"
    # The arrival the row carries is the arrival the plan froze.
    assert rows[2].split(",")[0].startswith(saved["plan"]["legs"][0]["arrived_at"][:19])

    pdf = client.get(f"/v1/saved-plans/{saved['id']}/pdf")
    assert pdf.status_code == 200
    assert pdf.headers["content-type"] == "application/pdf"
    assert pdf.content.startswith(b"%PDF")


def test_a_saved_export_carries_its_waypoints_and_depth_warning(client: TestClient) -> None:
    """The stored waypoints and the alternate warning travel into GPX and CSV (SCRUM-1424)."""
    rig = _rig(client)
    saved = _save(client, rig)

    gpx = client.get(f"/v1/saved-plans/{saved['id']}/gpx").text
    root = ElementTree.fromstring(gpx)
    metadata_desc = root.find(f"{{{GPX_NAMESPACE}}}metadata/{{{GPX_NAMESPACE}}}desc")
    assert metadata_desc is not None and metadata_desc.text == PLAN_EXPORT_MARKER
    assert "start WP01" in gpx
    assert ALTERNATE_DEPTH_WARNING in gpx

    csv_rows = client.get(f"/v1/saved-plans/{saved['id']}/csv").text.splitlines()
    assert f"# warning: {ALTERNATE_DEPTH_WARNING}" in csv_rows
    assert any(",waypoint,start,WP01," in row for row in csv_rows)


def test_a_saved_plan_export_carries_the_frozen_plan_payload_for_round_trip(
    client: TestClient,
) -> None:
    """The saved plan's own frozen documents travel in the GPX extension (SCRUM-1505)."""
    rig = _rig(client)
    saved = _save(client, rig)

    gpx = client.get(f"/v1/saved-plans/{saved['id']}/gpx")
    assert gpx.status_code == 200, gpx.text
    check_gpx(gpx.text)
    root = ElementTree.fromstring(gpx.text)
    plan = root.find(
        f"{{{GPX_NAMESPACE}}}metadata/{{{GPX_NAMESPACE}}}extensions/{{{PLAN_EXPORT_NAMESPACE}}}plan"
    )
    assert plan is not None
    assert plan.attrib == {"version": "1"}
    assert plan.text is not None
    payload = json.loads(plan.text)
    assert payload["format"] == PLAN_EXPORT_FORMAT
    assert payload["name"] == saved["name"]
    assert payload["created_at"].endswith("Z")
    assert payload["inputs"] == saved["inputs"]
    with client.app.state.session_factory() as session:  # type: ignore[attr-defined]
        row = session.get(SavedPlan, saved["id"])
        assert row is not None
        # The payload carries the stored documents byte for byte, not a re-evaluated plan.
        assert payload["inputs"] == row.inputs
        assert payload["plan"] == row.plan
    assert payload["plan"]["duration_seconds"] == saved["plan"]["duration_seconds"]


def test_a_saved_plan_export_over_the_size_limit_is_refused(client: TestClient) -> None:
    """A stored plan whose export passes 2 MiB is a 422, not a trimmed file (SCRUM-1505)."""
    rig = _rig(client)
    saved = _save(client, rig)
    with client.app.state.session_factory() as session:  # type: ignore[attr-defined]
        row = session.get(SavedPlan, saved["id"])
        assert row is not None
        row.plan = {**row.plan, "padding": "x" * (2 * 1024 * 1024)}
        session.commit()

    response = client.get(f"/v1/saved-plans/{saved['id']}/gpx")

    assert response.status_code == 422, response.text
    assert "at most 2 MiB" in response.json()["detail"]


def test_a_saved_export_of_an_unknown_plan_is_a_404(client: TestClient) -> None:
    for suffix in ("gpx", "csv", "pdf"):
        assert client.get(f"/v1/saved-plans/9999/{suffix}").status_code == 404


def test_a_stored_plan_too_long_for_a_plotter_is_refused_by_name(client: TestClient) -> None:
    """A plan saved before a limit moved still exports as a sentence, not a broken file."""
    rig = _rig(client)
    saved = _save(client, rig)
    with client.app.state.session_factory() as session:  # type: ignore[attr-defined]
        row = session.get(SavedPlan, saved["id"])
        assert row is not None
        row.inputs = {
            **row.inputs,
            "marks": [
                {"name": f"WP{index:03d}", "latitude": 48.5, "longitude": -122.9}
                for index in range(200)
            ],
        }
        session.commit()

    response = client.get(f"/v1/saved-plans/{saved['id']}/gpx")

    assert response.status_code == 422, response.text
    assert "at most" in response.json()["detail"]


def test_a_plan_for_another_legs_course_is_refused(client: TestClient) -> None:
    rig = _rig(client)
    other = client.post(
        f"/v1/legs/{rig['event']['legs'][1]['id']}/courses",
        json={
            "marks": [
                {"name": "Start", "latitude": 48.5, "longitude": -122.9, "position": 0},
                {"name": "Finish", "latitude": 48.6, "longitude": -122.8, "position": 1},
            ],
        },
    ).json()

    response = client.post(
        f"/v1/legs/{rig['leg']['id']}/plans/saved",
        json={"request": {**_body(rig), "course_id": other["id"]}},
    )

    assert response.status_code == 409, response.text
    assert "does not belong to leg" in response.json()["detail"]


MOMENT = datetime(2026, 12, 5, 21, 30, tzinfo=UTC)

PINNED_INPUTS: dict[str, Any] = {
    "pins": {
        "boat": {"name": "Margaret II"},
        "polars": {
            "name": "ORC certificate",
            "source": "ORC 2026 certificate PDF",
            "confidence": "measured",
        },
        "course": {"version": 3},
    },
    "starts_at": "2026-11-07T10:00:00+00:00",
    "conditions": {
        "wind_from_deg": 124.0,
        "wind_knots": 12.0,
        "current_set_deg": 15.0,
        "current_drift_knots": 0.5,
    },
    "conditions_source": {
        "source": "NOAA HRRR (3 km) via Open-Meteo",
        "mode": "archived",
        "detail": "an archived model forecast",
        "resolution_km": 3,
        "retrieved_at": "2026-12-05T21:30:00+00:00",
        "model_run_at": "2026-12-05T18:00:00+00:00",
    },
    "change_margin": 0.02,
    "time_zone": "America/Los_Angeles",
    "course_name": "Day one",
    "boat_dimensions": "LOA 12 m",
    "marks": [
        {"name": "Start", "latitude": 48.5, "longitude": -122.9, "rounding": None},
        {"name": "Peapod Rocks", "latitude": 48.6, "longitude": -122.8, "rounding": "starboard"},
    ],
    "request": {"conditions_series": {"wind": [], "current": []}},
}


def test_a_plan_saved_before_the_sampling_reads_without_end_figures() -> None:
    """A schedule kept before SCRUM-1103 holds one reading per leg, so it has no far end."""
    plan = evaluate(
        (("Start", 48.5, -122.9), ("Peapod Rocks", 48.6, -122.8)),
        PolarTable.from_points(generic_j120()),
        Conditions(
            wind_from_deg=124.0,
            wind_knots=12.0,
            current_set_deg=15.0,
            current_drift_knots=0.5,
        ),
        starts_at=datetime(2026, 11, 7, 10, 0, tzinfo=UTC),
    )
    document = plan_document(plan)
    for leg in document["legs"]:
        leg.pop("end_wind_from_deg")
        leg.pop("end_tws_knots")
    read_back = plan_from_document(document)
    assert read_back.legs[0].end_tws_knots is None
    assert read_back.legs[0].end_wind_from_deg is None


def test_a_plan_document_round_trips_a_mid_leg_sail_change() -> None:
    """A change after the start is part of the saved schedule, and an older one has none.

    The chips and the printed list read the change from the saved plan, so a save that dropped it
    would draw a leg differently from the schedule it was saved with (SCRUM-1104).
    """
    from datetime import timedelta

    from app.weather import CurrentSample, WindSample, conditions_series

    start = datetime(2026, 11, 7, 16, 0, tzinfo=UTC)
    series = conditions_series(
        (
            WindSample(at=start, from_deg=90.0, knots=12.0),
            WindSample(at=start + timedelta(hours=1), from_deg=160.0, knots=12.0),
        ),
        (
            CurrentSample(at=start, set_deg=0.0, drift_knots=0.0),
            CurrentSample(at=start + timedelta(hours=1), set_deg=0.0, drift_knots=0.0),
        ),
    )
    plan = evaluate(
        (("Start", 48.0, -122.0), ("North mark", 48.1, -122.0)),
        PolarTable.from_points(generic_j120()),
        series,
        starts_at=start,
    )
    assert plan.legs[0].sail_changes

    document = plan_document(plan)
    assert document["legs"][0]["sail_changes"][-1]["sail"] == "Main + Spinnaker light"
    assert plan_from_document(document) == plan

    # A plan saved before the sail was chosen along the leg holds no key at all, and reads back
    # with no change rather than a refusal.
    for leg in document["legs"]:
        leg.pop("sail_changes")
    assert plan_from_document(document).legs[0].sail_changes == ()


def test_a_plan_document_round_trips_a_routed_line() -> None:
    """A routed leg keeps its solved line, not only the two marks its chord would join."""
    plan = Plan(
        legs=(
            PlannedLeg(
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
                started_at=datetime(2026, 11, 7, 10, 0, tzinfo=UTC),
                arrived_at=datetime(2026, 11, 7, 11, 2, 30, tzinfo=UTC),
                warnings=("leg 1: a warning",),
                points=(
                    TrackPoint(48.5, -122.9, datetime(2026, 11, 7, 10, 0, tzinfo=UTC)),
                    TrackPoint(48.55, -122.85, datetime(2026, 11, 7, 10, 31, tzinfo=UTC)),
                    TrackPoint(48.6, -122.8, datetime(2026, 11, 7, 11, 2, 30, tzinfo=UTC)),
                ),
            ),
        ),
        distance_nm=6.2,
        duration_seconds=3750.0,
        arrived_at=datetime(2026, 11, 7, 11, 2, 30, tzinfo=UTC),
        warnings=("the plan's own warning",),
    )

    document = plan_document(plan)

    assert document["legs"][0]["points"][1] == {
        "latitude": 48.55,
        "longitude": -122.85,
        "arrived_at": "2026-11-07T10:31:00+00:00",
        "heading_deg": None,
        "twa_deg": None,
    }
    assert plan_from_document(document) == plan


def test_a_plan_document_round_trips_tacks_and_gybes_and_an_old_plan_has_none() -> None:
    """The reading that steers each point and its marks travel with a saved plan (SCRUM-1124)."""
    start = datetime(2026, 11, 7, 10, 0, tzinfo=UTC)
    mark_time = datetime(2026, 11, 7, 10, 1, tzinfo=UTC)
    plan = Plan(
        legs=(
            PlannedLeg(
                index=1,
                from_waypoint="WP01",
                to_waypoint="WP02",
                from_mark="Start",
                to_mark="Finish",
                bearing_deg=0.0,
                distance_nm=1.0,
                twa_deg=30.0,
                tws_knots=12.0,
                wind_from_deg=0.0,
                current_set_deg=0.0,
                current_drift_knots=0.0,
                boat_speed_knots=6.0,
                ground_speed_knots=6.0,
                sail="Genoa 2",
                outside_range=False,
                started_at=start,
                arrived_at=mark_time,
                points=(
                    TrackPoint(48.0, -122.0, start, heading_deg=30.0, twa_deg=30.0),
                    TrackPoint(48.01, -122.0, mark_time, heading_deg=330.0, twa_deg=30.0),
                ),
                manoeuvres=(Manoeuvre("tack", 48.01, -122.0, mark_time),),
            ),
        ),
        distance_nm=1.0,
        duration_seconds=600.0,
        arrived_at=mark_time,
        warnings=(),
    )

    document = plan_document(plan)
    leg = document["legs"][0]
    assert leg["points"][0]["heading_deg"] == 30.0
    assert leg["points"][0]["twa_deg"] == 30.0
    assert leg["manoeuvres"] == [
        {
            "kind": "tack",
            "latitude": 48.01,
            "longitude": -122.0,
            "arrived_at": "2026-11-07T10:01:00Z",
        }
    ]
    assert plan_from_document(document) == plan
    assert SavedPlanDocument.model_validate(document).legs[0].manoeuvres[0].kind == "tack"

    # A plan saved before the points carried a heading or TWA holds neither key; it reads back
    # with no mark rather than a refusal.
    for point in leg["points"]:
        point.pop("heading_deg")
        point.pop("twa_deg")
    leg.pop("manoeuvres")
    old = plan_from_document(document)
    assert old.legs[0].points[0].heading_deg is None
    assert old.legs[0].manoeuvres == ()
    old_document = SavedPlanDocument.model_validate(document)
    assert old_document.legs[0].points[0].heading_deg is None
    assert old_document.legs[0].manoeuvres == []


def test_a_sheet_prints_the_provenance_the_plan_was_saved_with() -> None:
    source = sheet_source(PINNED_INPUTS, generated_at=MOMENT)

    assert source.boat_name == "Margaret II"
    assert source.polar_name == "ORC certificate"
    assert source.polar_confidence == "measured"
    assert source.course_version == 3
    assert source.conditions_source == "NOAA HRRR (3 km) via Open-Meteo"
    assert source.conditions_mode == "archived"
    assert source.conditions_resolution_km == 3
    assert source.conditions_retrieved_at == datetime(2026, 12, 5, 21, 30, tzinfo=UTC)
    # The data date is the model's, kept as it was saved (SCRUM-1106).
    assert source.conditions_model_run_at == datetime(2026, 12, 5, 18, 0, tzinfo=UTC)
    assert source.rounding == (None, "starboard")
    assert source.conditions_per_leg is True
    assert source.generated_at == MOMENT


def test_a_sheet_of_a_hand_entered_plan_says_so() -> None:
    typed = sheet_source(
        {**PINNED_INPUTS, "conditions_source": None, "request": {}}, generated_at=MOMENT
    )

    assert typed.conditions_source is None
    assert typed.conditions_mode is None
    assert typed.conditions_detail is None
    assert typed.conditions_retrieved_at is None
    assert typed.conditions_model_run_at is None
    assert typed.conditions_resolution_km is None
    assert typed.conditions_per_leg is False


def test_a_source_without_a_retrieval_time_prints_none() -> None:
    """A hand-built snapshot need not carry one; the sheet says nothing rather than a bedtime."""
    source = sheet_source(
        {
            **PINNED_INPUTS,
            "conditions_source": {**PINNED_INPUTS["conditions_source"], "retrieved_at": None},
        },
        generated_at=MOMENT,
    )

    assert source.conditions_retrieved_at is None


def test_an_old_saved_plan_with_course_provenance_opens_without_confirmation_text() -> None:
    """SCRUM-1454: old course kind fields in a saved plan are ignored, with no warning or text."""
    plan = evaluate(
        (("Start", 48.5, -122.9), ("Peapod Rocks", 48.6, -122.8)),
        PolarTable.from_points(generic_j120()),
        Conditions(
            wind_from_deg=124.0,
            wind_knots=12.0,
            current_set_deg=15.0,
            current_drift_knots=0.5,
        ),
        starts_at=datetime(2026, 11, 7, 10, 0, tzinfo=UTC),
    )
    document = plan_document(plan)
    assert "course_kind" not in document
    document["course_kind"] = "official"
    document["warnings"] = [
        "the course is official, not verified by the crew; this plan follows a track nobody "
        "has confirmed"
    ]
    # Pydantic ignores the old document field instead of requiring it.
    assert SavedPlanDocument.model_validate(document).legs
    read = plan_from_document(document)
    assert read.legs
    assert not hasattr(read, "course_kind")
    assert read.warnings == ()
    old_inputs = {
        **PINNED_INPUTS,
        "pins": {**PINNED_INPUTS["pins"], "course": {"kind": "official", "version": 3}},
    }
    source = sheet_source(old_inputs, generated_at=MOMENT)
    assert source.course_version == 3
    assert not hasattr(source, "course_kind")
