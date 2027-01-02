"""The plan as a file: labels, formatting, and the two renderers on their own."""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from xml.etree import ElementTree

import pytest

from app.evaluate import (
    DepthPlan,
    DepthPlans,
    Plan,
    PlannedLeg,
    TrackPoint,
    Waypoint,
)
from app.exports import (
    ALTERNATE_DEPTH_WARNING,
    CSV_COLUMNS,
    GPX_NAMESPACE,
    MAX_GPX_EXPORT_BYTES,
    MAX_GPX_WAYPOINTS,
    MAX_ROUTE_POINTS,
    NOT_A_NAVIGATION_INSTRUCTION,
    PLAN_EXPORT_FORMAT,
    PLAN_EXPORT_MARKER,
    PLAN_EXPORT_NAMESPACE,
    csv_document,
    format_number,
    format_time,
    gpx_document,
    plan_export_payload,
    polar_line,
    route_gpx_document,
    waypoint_labels,
)
from app.gpxcheck import check_gpx

START = datetime(2026, 11, 7, 16, 0, tzinfo=UTC)
MARKS = (("Start", 48.5, -122.9), ("Peapod Rocks", 48.6, -122.8), ("Finish", 48.55, -122.75))


def _leg(index: int, *, outside: bool = False) -> PlannedLeg:
    """One leg of a two-leg plan, with the numbers a real one carries."""
    return PlannedLeg(
        index=index,
        from_waypoint=f"M0{index}",
        to_waypoint=f"M0{index + 1}",
        from_mark=MARKS[index - 1][0],
        to_mark=MARKS[index][0],
        bearing_deg=55.0,
        distance_nm=7.29,
        twa_deg=155.0,
        tws_knots=12.0,
        wind_from_deg=205.0,
        current_set_deg=14.0,
        current_drift_knots=0.58,
        boat_speed_knots=8.13,
        ground_speed_knots=8.59,
        sail="Spinnaker light",
        outside_range=outside,
        started_at=START + timedelta(hours=index - 1),
        arrived_at=START + timedelta(minutes=50 * index),
    )


def _plan(*legs: PlannedLeg, warnings: tuple[str, ...] = ()) -> Plan:
    """A plan built from the given legs, with totals that follow from them."""
    return Plan(
        legs=legs,
        distance_nm=sum(leg.distance_nm for leg in legs),
        duration_seconds=(legs[-1].arrived_at - legs[0].started_at).total_seconds(),
        arrived_at=legs[-1].arrived_at,
        warnings=warnings,
    )


def test_two_digit_labels_are_the_default() -> None:
    """Three marks read M01..M03: a cockpit sheet wants two digits, not one (SCRUM-1462)."""
    assert waypoint_labels(["Start", "Peapod", "Finish"]) == ["M01", "M02", "M03"]


def test_a_hundred_marks_widen_to_three_digits() -> None:
    """`M100` must not sort between `M10` and `M11`, so the width follows the count."""
    labels = waypoint_labels([f"mark {index}" for index in range(101)])
    assert labels[0] == "M001"
    assert labels[99] == "M100"
    assert labels[100] == "M101"


def test_times_are_iso_utc_with_a_z() -> None:
    """One format for every file: the same instant written the same way."""
    assert format_time(START) == "2026-11-07T16:00:00Z"
    pacific = datetime(2026, 11, 7, 8, 0, tzinfo=UTC).astimezone()
    assert format_time(pacific) == "2026-11-07T08:00:00Z"


def test_numbers_take_the_precision_asked_for() -> None:
    """Speeds read as knots to two places; an angle to one."""
    assert format_number(8.129) == "8.13"
    assert format_number(155.04, 1) == "155.0"


def test_the_csv_has_the_schedule_a_crew_reads() -> None:
    """The gun, then each arrival: sail, conditions, and the flag when a leg is off the table."""
    rows = csv_document(_plan(_leg(1, outside=True), _leg(2)), MARKS).splitlines()
    assert rows[0] == ",".join(CSV_COLUMNS)
    assert "object" in CSV_COLUMNS
    start = "2026-11-07T16:00:00Z,M01,Start,start,Spinnaker light"
    assert rows[1] == (f"{start},TWA 155.0 TWS 12.0 BS 8.13 GS 8.59,mark,start,M01,")
    assert rows[2] == (
        "2026-11-07T16:50:00Z,M02,Peapod Rocks,arrive,Spinnaker light,"
        "TWA 155.0 TWS 12.0 BS 8.13 GS 8.59,mark,round,M02,true"
    )
    assert rows[3].endswith(",mark,finish,M03,false")


def test_the_csv_names_each_waypoint_and_the_depth_warning() -> None:
    """One row per waypoint in order, with its kind, and a warning line while alternate is shown."""
    warning = (
        "The course could be finished 00:10 sooner, but the track touches areas not covered by "
        "existing reference data."
    )
    plan = replace(
        _plan(_leg(1), _leg(2)),
        waypoints=(
            Waypoint("WP01", 48.5, -122.9, "start", 0),
            Waypoint("WP04", 48.54, -122.86, "tack", 1),
            Waypoint("WP05", 48.56, -122.84, "sail_change", 2),
            Waypoint("U1", 48.58, -122.82, "user", 3, True),
        ),
        depth_plans=DepthPlans(
            baseline=DepthPlan(3600.0),
            alternate=DepthPlan(3000.0, message=warning, warning=True),
            shown="alternate",
        ),
    )

    rows = csv_document(plan, MARKS).splitlines()
    waypoint_rows = [
        row.split(",")
        for row in rows
        if not row.startswith("#") and row.split(",")[6] == "waypoint"
    ]
    assert [row[8] for row in waypoint_rows] == ["WP01", "WP04", "WP05", "U1"]
    assert [row[7] for row in waypoint_rows] == ["start", "tack", "sail_change", "user"]
    assert f"# warning: {warning}" in rows


def test_the_csv_says_the_depth_warning_when_the_alternate_is_the_only_plan() -> None:
    """With no message of its own, the alternate still gets the standard warning line."""
    plan = replace(
        _plan(_leg(1), _leg(2)),
        depth_plans=DepthPlans(alternate=DepthPlan(3000.0, warning=True), shown="alternate"),
    )
    assert f"# warning: {ALTERNATE_DEPTH_WARNING}" in csv_document(plan, MARKS).splitlines()


def test_the_csv_names_the_polar_behind_the_schedule() -> None:
    """SCRUM-1040: the last line says which table the numbers came from, or that nobody said."""
    rows = csv_document(
        _plan(_leg(1), _leg(2)),
        MARKS,
        polar=polar_line("J/120 generic", "", "generic"),
    ).splitlines()

    assert rows[-1] == "# polar: J/120 generic, source: source not given (confidence: generic)"
    # The schedule's own rows keep their places: a reader counting rows is not shifted.
    assert rows[0] == ",".join(CSV_COLUMNS)


def test_the_gpx_carries_the_marks_the_warnings_and_the_margin() -> None:
    """A plotter keeps no provenance, so the track's description has to."""
    document = gpx_document(
        _plan(_leg(1), _leg(2), warnings=("leg 1: needs a tack",)),
        MARKS,
        boat_name="Margaret II",
        course_name="Day one",
        change_margin=0.02,
    )
    assert document.startswith("<?xml version='1.0' encoding='utf-8'?>")
    assert 'xmlns="http://www.topografix.com/GPX/1/1"' in document
    assert document.count("<wpt ") == 3
    assert "<name>M01</name>" in document
    assert "<desc>Start</desc>" in document
    assert "sail-change margin: 2.0%" in document
    assert "leg 1: needs a tack" in document
    # The file says what it is not, as well as what it is (SCRUM-823).
    assert NOT_A_NAVIGATION_INSTRUCTION in document


def test_the_gpx_marks_itself_as_a_plan_export_and_names_each_role_and_side() -> None:
    """The metadata marker, the comment on every wpt and its role and side (SCRUM-1424)."""
    marks = (
        ("Start", 48.5, -122.9, "none", "start"),
        ("Peapod Rocks", 48.6, -122.8, "starboard", "round"),
        ("Log line", 48.55, -122.75, "none", "log"),
    )
    document = gpx_document(
        _plan(_leg(1), _leg(2)),
        marks,
        boat_name="Margaret II",
        course_name="Day one",
        change_margin=0.02,
    )
    root = ElementTree.fromstring(document)
    metadata_desc = root.find(f"{{{GPX_NAMESPACE}}}metadata/{{{GPX_NAMESPACE}}}desc")
    assert metadata_desc is not None and metadata_desc.text == PLAN_EXPORT_MARKER
    comments = [
        element.text for element in root.findall(f"{{{GPX_NAMESPACE}}}wpt/{{{GPX_NAMESPACE}}}cmt")
    ]
    assert comments == [
        "role: start; side: none",
        "role: round; side: starboard",
        "role: log; side: none",
    ]


def test_the_gpx_names_waypoints_as_track_points_and_warns_for_the_alternate() -> None:
    """Waypoints are named track points, not wpt, with the depth warning in the track."""
    warning = (
        "The course could be finished 00:10 sooner, but the track touches areas not covered by "
        "existing reference data."
    )
    plan = replace(
        _plan(_leg(1), _leg(2)),
        waypoints=(
            Waypoint("WP01", 48.5, -122.9, "start", 0),
            Waypoint("WP04", 48.55, -122.86, "tack", 1),
            Waypoint("WP05", 48.57, -122.83, "sail_change", 2, True),
        ),
        depth_plans=DepthPlans(
            baseline=DepthPlan(3600.0),
            alternate=DepthPlan(3000.0, message=warning, warning=True),
            shown="alternate",
        ),
    )
    document = gpx_document(
        plan, MARKS, boat_name="Margaret II", course_name="Day one", change_margin=0.02
    )
    root = ElementTree.fromstring(document)
    assert len(root.findall(f"{{{GPX_NAMESPACE}}}wpt")) == len(MARKS)
    names = [
        element.text
        for element in root.findall(
            f"{{{GPX_NAMESPACE}}}trk/{{{GPX_NAMESPACE}}}trkseg/"
            f"{{{GPX_NAMESPACE}}}trkpt/{{{GPX_NAMESPACE}}}name"
        )
    ]
    assert "start WP01" in names
    assert "tack WP04" in names
    assert "sail_change WP05" in names
    description = root.find(f"{{{GPX_NAMESPACE}}}trk/{{{GPX_NAMESPACE}}}desc")
    assert description is not None and description.text is not None
    assert warning in description.text


def test_a_saved_plan_document_exports_its_waypoints_and_depth_warning() -> None:
    """The saved document round trip keeps what the saved-plan exports need (SCRUM-1424)."""
    from app.stored import plan_document, plan_from_document

    warning = (
        "The course could be finished 00:10 sooner, but the track touches areas not covered by "
        "existing reference data."
    )
    plan = replace(
        _plan(_leg(1), _leg(2)),
        waypoints=(Waypoint("WP01", 48.5, -122.9, "start", 0),),
        depth_plans=DepthPlans(
            baseline=DepthPlan(3600.0),
            alternate=DepthPlan(3000.0, message=warning, warning=True),
            shown="alternate",
        ),
    )
    restored = plan_from_document(plan_document(plan))
    gpx = gpx_document(
        restored, MARKS, boat_name="Margaret II", course_name="Day one", change_margin=0.02
    )
    csv = csv_document(restored, MARKS)
    assert "start WP01" in gpx
    assert warning in gpx
    assert f"# warning: {warning}" in csv.splitlines()
    assert ",waypoint,start,WP01," in csv


def test_a_routed_plan_is_drawn_along_the_line_it_was_found_on() -> None:
    """A routed plan's track is its points, and each mark's point still carries its label."""
    routed = _plan(
        replace(
            _leg(1),
            points=(
                TrackPoint(latitude=48.5, longitude=-122.9, arrived_at=START),
                TrackPoint(
                    latitude=48.55, longitude=-122.86, arrived_at=START + timedelta(minutes=30)
                ),
                TrackPoint(
                    latitude=48.6, longitude=-122.8, arrived_at=START + timedelta(minutes=50)
                ),
            ),
        ),
        replace(
            _leg(2),
            points=(
                TrackPoint(
                    latitude=48.6, longitude=-122.8, arrived_at=START + timedelta(minutes=50)
                ),
                TrackPoint(
                    latitude=48.55, longitude=-122.75, arrived_at=START + timedelta(minutes=80)
                ),
            ),
        ),
    )
    document = gpx_document(
        routed, MARKS, boat_name="Margaret II", course_name="Day one", change_margin=0.02
    )

    assert "the line the planner found" in document
    # The point a routed leg ends on is its mark, so the label the map uses names it.
    assert "<name>M02</name>" in document
    assert "<name>M03</name>" in document
    assert document.count("<trkpt ") > len(MARKS)


def test_the_finish_label_stays_on_the_finish_mark_not_the_extension() -> None:
    """The track ends past the finish mark, and the mark's label sits on the mark (SCRUM-1465)."""
    routed = _plan(
        _leg(1),
        replace(
            _leg(2),
            points=(
                TrackPoint(
                    latitude=48.6, longitude=-122.8, arrived_at=START + timedelta(minutes=50)
                ),
                TrackPoint(
                    latitude=48.55, longitude=-122.75, arrived_at=START + timedelta(minutes=80)
                ),
                TrackPoint(
                    latitude=48.55, longitude=-122.7489, arrived_at=START + timedelta(minutes=80)
                ),
            ),
        ),
    )
    root = ElementTree.fromstring(
        gpx_document(
            routed, MARKS, boat_name="Margaret II", course_name="Day one", change_margin=0.02
        )
    )
    points = root.findall(f".//{{{GPX_NAMESPACE}}}trkpt")
    names = [point.findtext(f"{{{GPX_NAMESPACE}}}name") for point in points]
    assert "M03" in names
    assert names[-1] is None
    finish_index = names.index("M03")
    finish_point = points[finish_index]
    assert float(finish_point.attrib["lon"]) == pytest.approx(-122.75)


def test_a_route_file_says_what_it_is_not() -> None:
    """A route handed to a plotter carries the warning its description has room for."""
    document = route_gpx_document(
        ((48.5, -122.9), (48.6, -122.8)),
        name="Margaret II",
        course_name="Day one",
    )
    assert "route: Margaret II; course: Day one; points: 2" in document
    assert NOT_A_NAVIGATION_INSTRUCTION in document


def test_a_plan_with_no_warnings_says_none() -> None:
    """Silence in the description would read as a file nobody explained."""
    document = gpx_document(
        _plan(_leg(1), _leg(2)),
        MARKS,
        boat_name="Margaret II",
        course_name="Day one",
        change_margin=0.035,
    )
    assert "warnings: none" in document
    assert "sail-change margin: 3.5%" in document


def test_a_course_past_the_gpx_limit_is_refused() -> None:
    """The limit is enforced where the file is written, with the count in the message."""
    marks = tuple((f"Mark {index}", 48.5, -122.9) for index in range(MAX_GPX_WAYPOINTS + 1))
    legs = tuple(
        replace(_leg(1), index=index, arrived_at=START + timedelta(minutes=index))
        for index in range(1, MAX_GPX_WAYPOINTS + 1)
    )
    with pytest.raises(ValueError, match=f"at most {MAX_GPX_WAYPOINTS} waypoints"):
        gpx_document(
            _plan(*legs),
            marks,
            boat_name="Margaret II",
            course_name="Day one",
            change_margin=0.02,
        )


def test_a_label_a_plotter_cannot_hold_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    """A future label longer than eight characters must fail here, not on the water."""
    monkeypatch.setattr(
        "app.exports.waypoint_labels",
        lambda names: [f"WAYPOINT-NUMBER-{index}" for index in range(1, len(names) + 1)],
    )
    with pytest.raises(ValueError, match="8 characters"):
        gpx_document(
            _plan(_leg(1)),
            MARKS,
            boat_name="Margaret II",
            course_name="Day one",
            change_margin=0.02,
        )


def test_the_route_gpx_is_a_track_through_its_points() -> None:
    """The route's file is the line that was solved, not the course the SI published."""
    document = route_gpx_document(
        [(48.5, -122.9), (48.55, -122.85), (48.6, -122.8)],
        name="Sunday route",
        course_name="Day one",
        marks=MARKS,
    )
    assert document.startswith("<?xml version='1.0' encoding='utf-8'?>")
    assert document.count("<trkpt ") == 3
    # The course's marks stay visible even where the route does not pass them.
    assert document.count("<wpt ") == len(MARKS)
    # A point on a mark carries its label; a point between marks says which route point it is.
    assert document.count("<name>M01</name>") == 2
    assert "route point 2" in document
    assert "points: 3" in document


def test_the_route_gpx_carries_the_note_it_is_given() -> None:
    """A file that does not say which line it is invites the wrong one being loaded."""
    document = route_gpx_document(
        [(48.5, -122.9), (48.6, -122.8)],
        name="Sunday route",
        course_name="Day one",
        note="the route the planner chose",
    )
    assert "the route the planner chose" in document
    assert "course: Day one" in document


def test_a_route_gpx_needs_two_points() -> None:
    """One point is not a track, and a plotter would draw nothing from it."""
    with pytest.raises(ValueError, match="at least two positions"):
        route_gpx_document([(48.5, -122.9)], name="Route", course_name="Day one")


def test_a_route_past_the_point_limit_is_refused() -> None:
    """A track log pasted in whole is refused with the count, not truncated."""
    positions = [(48.5, -122.9)] * (MAX_ROUTE_POINTS + 1)
    with pytest.raises(ValueError, match=f"at most {MAX_ROUTE_POINTS} points"):
        route_gpx_document(positions, name="Route", course_name="Day one")


def test_a_saved_plan_export_carries_the_versioned_plan_payload() -> None:
    """The writer's payload validates as GPX 1.1 and reads back as JSON (SCRUM-1505)."""
    payload = plan_export_payload(
        name="Saturday",
        created_at=START,
        inputs={"course_name": "Day one", "starts_at": START.isoformat()},
        plan={"legs": [], "waypoints": [], "depth_plans": {}},
    )
    document = gpx_document(
        _plan(_leg(1), _leg(2)),
        MARKS,
        boat_name="Margaret II",
        course_name="Day one",
        change_margin=0.02,
        payload=payload,
    )
    check_gpx(document)
    root = ElementTree.fromstring(document)
    plan = root.find(
        f"{{{GPX_NAMESPACE}}}metadata/{{{GPX_NAMESPACE}}}extensions/{{{PLAN_EXPORT_NAMESPACE}}}plan"
    )
    assert plan is not None
    assert plan.attrib == {"version": "1"}
    assert plan.text is not None
    assert json.loads(plan.text) == payload
    assert payload["format"] == PLAN_EXPORT_FORMAT
    assert payload["created_at"] == "2026-11-07T16:00:00Z"
    # The canonical planned-line shape stays: marks, track and the marker as before.
    metadata_desc = root.find(f"{{{GPX_NAMESPACE}}}metadata/{{{GPX_NAMESPACE}}}desc")
    assert metadata_desc is not None and metadata_desc.text == PLAN_EXPORT_MARKER
    assert document.count("<wpt ") == len(MARKS)
    assert "<trkpt " in document


def test_a_fresh_plan_export_has_no_plan_payload() -> None:
    """Only a saved plan export carries the extension (SCRUM-1505)."""
    document = gpx_document(
        _plan(_leg(1), _leg(2)),
        MARKS,
        boat_name="Margaret II",
        course_name="Day one",
        change_margin=0.02,
    )
    assert "<extensions>" not in document
    assert PLAN_EXPORT_NAMESPACE not in document


def test_a_plan_payload_holding_a_cdata_end_still_reads_back() -> None:
    """A plan name with `]]>` in it cannot break the CDATA block (SCRUM-1505)."""
    payload = plan_export_payload(
        name="Saturday ]]> race",
        created_at=START,
        inputs={},
        plan={},
    )
    document = gpx_document(
        _plan(_leg(1), _leg(2)),
        MARKS,
        boat_name="Margaret II",
        course_name="Day one",
        change_margin=0.02,
        payload=payload,
    )
    check_gpx(document)
    root = ElementTree.fromstring(document)
    plan = root.find(
        f"{{{GPX_NAMESPACE}}}metadata/{{{GPX_NAMESPACE}}}extensions/{{{PLAN_EXPORT_NAMESPACE}}}plan"
    )
    assert plan is not None and plan.text is not None
    assert json.loads(plan.text)["name"] == "Saturday ]]> race"


def test_a_gpx_export_over_the_size_limit_is_refused() -> None:
    """An export over 2 MiB is a 422 at the route, never a trimmed file (SCRUM-1505)."""
    payload = plan_export_payload(
        name="Big",
        created_at=START,
        inputs={},
        plan={"padding": "x" * MAX_GPX_EXPORT_BYTES},
    )
    with pytest.raises(ValueError, match="at most 2 MiB"):
        gpx_document(
            _plan(_leg(1), _leg(2)),
            MARKS,
            boat_name="Margaret II",
            course_name="Day one",
            change_margin=0.02,
            payload=payload,
        )


def test_a_plan_export_past_the_route_point_limit_is_refused() -> None:
    """The planned line keeps the 2 000-point limit even without a payload (SCRUM-1505)."""
    points = tuple(TrackPoint(latitude=48.5, longitude=-122.9, arrived_at=START) for _ in range(3))
    points = points * (MAX_ROUTE_POINTS // len(points) + 1)
    plan = _plan(replace(_leg(1), points=points), _leg(2))
    with pytest.raises(ValueError, match=f"at most {MAX_ROUTE_POINTS} points"):
        gpx_document(
            plan,
            MARKS,
            boat_name="Margaret II",
            course_name="Day one",
            change_margin=0.02,
        )
