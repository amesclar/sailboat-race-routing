"""The GPX gate: the vendored schema, the documents this service writes, and one it must refuse."""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime, timedelta

import pytest

from app.evaluate import Plan, PlannedLeg
from app.exports import gpx_document, route_gpx_document
from app.gpxcheck import SCHEMA_PATH, GpxRefusal, check_gpx

START = datetime(2026, 11, 7, 16, 0, tzinfo=UTC)
MARKS = (("Start", 48.5, -122.9), ("Peapod Rocks", 48.6, -122.8))

# The checksum recorded beside the schema. A change here is a decision to replace the schema, not
# something a re-download should be able to do quietly.
VENDORED_SHA256 = "9e4d1988b862edbe556305b130f8f6f1b29864fefd0dc02d5dab04ccdd1f34d6"


def _leg(index: int) -> PlannedLeg:
    """One leg with the numbers a real one carries; only the shape matters to the schema."""
    return PlannedLeg(
        index=index,
        from_waypoint=f"WP0{index}",
        to_waypoint=f"WP0{index + 1}",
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
        outside_range=False,
        started_at=START + timedelta(hours=index - 1),
        arrived_at=START + timedelta(minutes=50 * index),
    )


def _plan() -> Plan:
    """A one-leg plan, which is all the schema needs to see a whole document."""
    legs = (_leg(1),)
    return Plan(
        course_kind="verified",
        legs=legs,
        distance_nm=7.29,
        duration_seconds=3000.0,
        arrived_at=legs[-1].arrived_at,
        warnings=(),
    )


def test_the_vendored_schema_is_the_document_recorded_beside_it() -> None:
    """The image ships this file, so its bytes are a pin like any other version."""
    assert SCHEMA_PATH.exists()
    assert hashlib.sha256(SCHEMA_PATH.read_bytes()).hexdigest() == VENDORED_SHA256


def test_a_plan_export_passes_the_schema() -> None:
    """The gate is not there to refuse the file this service writes."""
    check_gpx(
        gpx_document(
            _plan(), MARKS, boat_name="Margaret II", course_name="Day one", change_margin=0.02
        )
    )


def test_a_route_export_passes_the_schema() -> None:
    """The route's file is held to the same schema as the plan's."""
    check_gpx(
        route_gpx_document(
            [(48.5, -122.9), (48.55, -122.85)],
            name="Optimised route",
            course_name="Day one",
            marks=MARKS,
        )
    )


def test_a_broken_document_is_refused_with_the_schema_reason() -> None:
    """An attribute the schema does not define is exactly what a plotter would reject."""
    document = gpx_document(
        _plan(), MARKS, boat_name="Margaret II", course_name="Day one", change_margin=0.02
    )
    broken = document.replace("<wpt ", '<wpt bogus="x" ', 1)
    with pytest.raises(GpxRefusal, match="does not validate against GPX 1.1"):
        check_gpx(broken)


def test_the_schema_is_parsed_once() -> None:
    """Parsing the schema on every request would be a cost with no answer attached."""
    from app.gpxcheck import _schema

    assert _schema() is _schema()
