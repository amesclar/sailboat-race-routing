"""The domain model: sail defaults, the event-to-leg spine, and runs that pin their inputs."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, date, datetime

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import db
from app.evaluate import Conditions
from app.isochrone import Uniform, expand
from app.models import (
    SAIL_DEFAULTS,
    Base,
    BoatProfile,
    Course,
    Event,
    Leg,
    Mark,
    PolarPoint,
    PolarSet,
    Run,
    RunRoute,
    Sail,
    utcnow,
)
from app.polars import PolarTable


@pytest.fixture
def session() -> Iterator[Session]:
    engine = db.build_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    session = db.build_session_factory(engine)()
    try:
        yield session
    finally:
        session.close()


def _boat(session: Session) -> BoatProfile:
    boat = BoatProfile.create("Margaret II", loa_m=12.0, beam_m=3.6, draft_m=2.1)
    session.add(boat)
    session.flush()
    return boat


def _leg(session: Session) -> Leg:
    event = Event(
        name="Round the County 2026", starts_on=date(2026, 11, 7), time_zone="America/Los_Angeles"
    )
    event.legs = [Leg(number=1, name="Day one"), Leg(number=2, name="Day two")]
    session.add(event)
    session.flush()
    return event.legs[0]


def _course(session: Session, leg: Leg) -> Course:
    course = Course(kind="verified", source_quote="Leave Peapod Rocks to starboard")
    course.marks = [
        Mark(name="Start", latitude=48.5, longitude=-122.9, rounding=None, position=0),
        Mark(
            name="Peapod Rocks", latitude=48.6, longitude=-122.8, rounding="starboard", position=1
        ),
    ]
    leg.courses.append(course)
    session.flush()
    return course


def _polars(session: Session, boat: BoatProfile) -> PolarSet:
    polars = PolarSet(
        name="ORC certificate",
        source="ORC 2026 certificate PDF",
        confidence="measured",
    )
    polars.points = [
        PolarPoint(twa_deg=45.0, tws_knots=10.0, speed_knots=6.1),
        PolarPoint(twa_deg=90.0, tws_knots=10.0, speed_knots=7.4),
    ]
    boat.polar_sets.append(polars)
    session.flush()
    return polars


def test_a_new_profile_starts_with_the_editable_default_inventory() -> None:
    boat = BoatProfile.create("Margaret II")
    assert [sail.name for sail in boat.sails] == list(SAIL_DEFAULTS)
    assert [sail.position for sail in boat.sails] == list(range(len(SAIL_DEFAULTS)))


def test_the_inventory_can_be_renamed_reordered_extended_and_trimmed(session: Session) -> None:
    boat = _boat(session)
    boat.sails[1].name = "Jib top"
    boat.sails[0].position = 99
    boat.sails.append(Sail(name="Storm jib", position=100))
    del boat.sails[2]
    session.flush()

    stored = session.scalars(select(Sail).where(Sail.boat_profile_id == boat.id)).all()
    names = {sail.name for sail in stored}
    assert "Jib top" in names
    assert "Storm jib" in names
    assert len(stored) == len(SAIL_DEFAULTS)


def test_timestamps_are_written_in_utc() -> None:
    now = utcnow()
    assert now.tzinfo is UTC


def test_an_event_orders_its_legs_and_a_leg_keeps_one_course_per_kind(session: Session) -> None:
    leg = _leg(session)
    _course(session, leg)
    assert [item.number for item in leg.event.legs] == [1, 2]
    assert [mark.name for mark in leg.courses[0].marks] == ["Start", "Peapod Rocks"]
    assert leg.courses[0].marks[1].rounding == "starboard"


def test_a_course_edit_is_audited_and_the_source_quote_is_kept(session: Session) -> None:
    leg = _leg(session)
    course = _course(session, leg)
    stamped = course.updated_at
    assert course.source_quote == "Leave Peapod Rocks to starboard"

    course.version = 2
    course.marks[1].latitude = 48.61
    session.flush()

    assert course.version == 2
    assert course.updated_at >= stamped


def test_a_run_pins_the_values_it_was_planned_from(session: Session) -> None:
    boat = _boat(session)
    leg = _leg(session)
    course = _course(session, leg)
    polars = _polars(session, boat)

    run = Run.plan("Sunday morning", leg=leg, boat=boat, polars=polars, course=course)
    session.add(run)
    session.flush()

    assert run.pins["boat"]["name"] == "Margaret II"
    assert run.pins["boat"]["loa_m"] == 12.0
    assert run.pins["boat"]["sails"] == list(SAIL_DEFAULTS)
    assert run.pins["polars"]["confidence"] == "measured"
    assert run.pins["polars"]["points"][0] == {
        "twa_deg": 45.0,
        "tws_knots": 10.0,
        "speed_knots": 6.1,
    }
    assert run.pins["course"]["marks"][1]["name"] == "Peapod Rocks"


def test_editing_a_boat_after_a_run_leaves_the_saved_run_unchanged(session: Session) -> None:
    boat = _boat(session)
    leg = _leg(session)
    course = _course(session, leg)
    polars = _polars(session, boat)
    run = Run.plan("Sunday morning", leg=leg, boat=boat, polars=polars, course=course)
    run.leg = leg
    session.add(run)
    session.commit()

    boat.name = "Margaret II (renamed)"
    boat.loa_m = 12.2
    boat.version = 2
    boat.sails[1].name = "Heavy jib"
    session.commit()

    session.refresh(run)
    assert run.pins["boat"]["name"] == "Margaret II"
    assert run.pins["boat"]["loa_m"] == 12.0
    assert run.pins["boat"]["version"] == 1
    assert "Genoa 1" in run.pins["boat"]["sails"]


def test_deleting_a_leg_takes_its_runs_and_courses_with_it(session: Session) -> None:
    boat = _boat(session)
    leg = _leg(session)
    course = _course(session, leg)
    polars = _polars(session, boat)
    run = Run.plan("Sunday morning", leg=leg, boat=boat, polars=polars, course=course)
    run.leg = leg
    session.add(run)
    session.commit()

    session.delete(leg)
    session.commit()

    assert session.scalars(select(Run)).all() == []
    assert session.scalars(select(Course)).all() == []
    assert session.scalars(select(Mark)).all() == []


def test_a_run_records_when_it_was_saved(session: Session) -> None:
    boat = _boat(session)
    leg = _leg(session)
    course = _course(session, leg)
    polars = _polars(session, boat)
    run = Run.plan("Sunday morning", leg=leg, boat=boat, polars=polars, course=course)
    run.leg = leg
    session.add(run)
    session.flush()

    assert isinstance(run.created_at, datetime)
    assert run.name == "Sunday morning"


def test_a_run_records_the_route_it_planned_and_the_inputs_it_used(session: Session) -> None:
    boat = _boat(session)
    leg = _leg(session)
    course = _course(session, leg)
    polars = _polars(session, boat)
    conditions = Conditions(
        wind_from_deg=225.0,
        wind_knots=10.0,
        current_set_deg=0.0,
        current_drift_knots=0.0,
    )
    starts_at = datetime(2026, 11, 7, 12, 0, tzinfo=UTC)
    table = PolarTable.from_points(
        (point.twa_deg, point.tws_knots, point.speed_knots) for point in polars.points
    )
    route = expand((48.5, -122.9), (48.6, -122.8), table, Uniform(conditions), starts_at=starts_at)

    run = Run.plan(
        "Sunday morning",
        leg=leg,
        boat=boat,
        polars=polars,
        course=course,
        conditions=conditions,
        starts_at=starts_at,
    )
    run.route = RunRoute.of_route(route)
    session.add(run)
    session.commit()

    session.refresh(run)
    assert run.route is not None
    assert len(run.route.positions) > 1
    assert run.route.positions[0] == {
        "latitude": 48.5,
        "longitude": -122.9,
        "arrived_at": starts_at.isoformat(),
    }
    assert run.route.positions[-1]["arrived_at"] == run.route.arrived_at
    assert run.route.arrived_at == route.arrived_at.isoformat()
    assert run.route.distance_nm == route.distance_nm
    assert run.route.warnings == list(route.warnings)
    assert run.pins["route"] == {
        "starts_at": starts_at.isoformat(),
        "conditions": {
            "wind_from_deg": 225.0,
            "wind_knots": 10.0,
            "current_set_deg": 0.0,
            "current_drift_knots": 0.0,
        },
    }

    session.delete(run)
    session.commit()
    assert session.scalars(select(RunRoute)).all() == []


def test_a_run_planned_without_conditions_records_no_route(session: Session) -> None:
    boat = _boat(session)
    leg = _leg(session)
    course = _course(session, leg)
    polars = _polars(session, boat)

    run = Run.plan("Sunday morning", leg=leg, boat=boat, polars=polars, course=course)
    session.add(run)
    session.commit()

    session.refresh(run)
    assert run.route is None
    assert run.pins["route"] is None
