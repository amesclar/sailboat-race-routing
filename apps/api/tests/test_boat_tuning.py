"""Boat tuning values, the boat-type link, the model version and their outputs (SCRUM-1206)."""

from __future__ import annotations

import io
from collections.abc import Iterator
from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from pypdf import PdfReader
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import Session

from app.boat_tuning import (
    DEFAULT_TUNING,
    LABEL_ADJUSTMENT_FACTOR,
    LABEL_SAIL_CHANGE_PENALTY,
    Tuning,
    boat_tuning,
    resolve_tuning,
    tuning_from_inputs,
    validate_tuning,
)
from app.config import Settings
from app.evaluate import (
    DEFAULT_RULES,
    Conditions,
    SailAlong,
    SailRule,
    evaluate,
)
from app.main import create_app
from app.models import Base, BoatProfile, BoatType, SavedPlan
from app.planning_model import (
    PLANNING_MODEL_VERSION,
    changed_areas,
    mismatch_note,
)
from app.polar_sets import parsed_cells, store_on_hull
from app.polars import PolarTable, generic_j120
from app.route_course import route_course
from app.routing import HeldField
from app.schemas import BoatTypeIn
from app.upgrade import add_boat_tuning_and_type_link
from tests.support import fixed_weather
from tests.test_saved_plans import _body, _rig, _save

POLAR = PolarTable.from_points(generic_j120())


def _pdf_text(data: bytes) -> str:
    pages = PdfReader(io.BytesIO(data)).pages
    return " ".join(" ".join((page.extract_text() or "").split()) for page in pages)


MARKS = [("Start", 48.0, -123.0), ("Finish", 48.003, -123.0)]
CALM = Conditions(
    wind_from_deg=90.0, wind_knots=10.0, current_set_deg=90.0, current_drift_knots=0.0
)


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


def test_the_bounds_name_their_field_in_word() -> None:
    """Each tuning value outside its bounds is refused with the crew's label (SCRUM-1206)."""
    for bad, label in (
        (Tuning(0.4, 0.02, 90, 15), LABEL_ADJUSTMENT_FACTOR),
        (Tuning(1.6, 0.02, 90, 15), LABEL_ADJUSTMENT_FACTOR),
        (Tuning(float("nan"), 0.02, 90, 15), LABEL_ADJUSTMENT_FACTOR),
        (Tuning(1.0, 1.0, 90, 15), "change margin"),
        (Tuning(1.0, 0.02, 601, 15), LABEL_SAIL_CHANGE_PENALTY),
        (Tuning(1.0, 0.02, 90, 181), "Tack/gybe time"),
    ):
        with pytest.raises(ValueError, match=label):
            validate_tuning(bad)


def test_a_request_value_overrides_the_boat_and_none_uses_the_boat() -> None:
    boat = BoatProfile.create("Margaret II", adjustment_factor=1.1, change_margin=0.03)
    assert boat_tuning(boat) == Tuning(1.1, 0.03, 90, 15)

    effective = resolve_tuning(boat, adjustment_factor=0.9, tack_gybe_penalty_seconds=30)

    assert effective == Tuning(0.9, 0.03, 90, 30)


def test_an_old_saved_plan_reads_adjustment_one_and_no_penalties() -> None:
    """A plan saved before the tuning fields: 1.00, its stored margin, 0/0 (SCRUM-1206)."""
    old = tuning_from_inputs({"change_margin": 0.075})
    assert old == Tuning(1.0, 0.075, 0, 0)


def test_a_saved_tuning_block_is_read_as_pinned() -> None:
    pinned = tuning_from_inputs(
        {
            "change_margin": 0.5,
            "tuning": {
                "adjustment_factor": 0.9,
                "change_margin": 0.02,
                "sail_change_penalty_seconds": 60,
                "tack_gybe_penalty_seconds": 20,
            },
        }
    )
    assert pinned == Tuning(0.9, 0.02, 60, 20)


def test_the_model_note_names_the_areas_that_changed() -> None:
    assert mismatch_note(PLANNING_MODEL_VERSION) is None
    assert changed_areas(PLANNING_MODEL_VERSION) == ()
    assert changed_areas(3) == ("tack/gybe penalty",)
    note = mismatch_note(1)
    assert note is not None
    assert "version 1" in note and "boat and sail age adjustment" in note
    assert "Plan the route again" in note
    assert changed_areas(0)[0] == "initial planning model"
    # A stored version ahead of this build has no changed areas to name.
    ahead = mismatch_note(99)
    assert ahead is not None and "Changed since then" not in ahead


def test_scaled_polar_returns_the_same_table_for_one_and_scales_once_otherwise() -> None:
    assert POLAR.scaled(1.0) is POLAR
    scaled = POLAR.scaled(0.8)
    assert scaled.twa == POLAR.twa and scaled.tws == POLAR.tws
    assert scaled.speeds[0][0] == pytest.approx(POLAR.speeds[0][0] * 0.8)


def test_the_evaluator_scales_the_polar_once_and_validates_the_tuning() -> None:
    base = evaluate(MARKS, POLAR, CALM, starts_at=datetime(2026, 11, 7, 15, tzinfo=UTC))
    slower = evaluate(
        MARKS,
        POLAR,
        CALM,
        starts_at=datetime(2026, 11, 7, 15, tzinfo=UTC),
        adjustment_factor=0.8,
    )
    assert slower.legs[0].boat_speed_knots == pytest.approx(
        base.legs[0].boat_speed_knots * 0.8, abs=0.002
    )
    assert slower.duration_seconds > base.duration_seconds
    with pytest.raises(ValueError, match=LABEL_ADJUSTMENT_FACTOR):
        evaluate(
            MARKS,
            POLAR,
            CALM,
            starts_at=datetime(2026, 11, 7, 15, tzinfo=UTC),
            adjustment_factor=2.0,
        )
    with pytest.raises(ValueError, match=LABEL_SAIL_CHANGE_PENALTY):
        evaluate(
            MARKS,
            POLAR,
            CALM,
            starts_at=datetime(2026, 11, 7, 15, tzinfo=UTC),
            sail_change_penalty_seconds=601,
        )


def test_the_crew_sail_change_time_is_charged_once_in_the_eta_check() -> None:
    """A change pays only when the rest of the leg at the new sail beats the current sail plus the
    crew's sail-change time (SCRUM-1206)."""
    current = SailRule("Slow", 0, 180, 0, 40, 1.0)
    candidate = SailRule("Fast", 0, 180, 0, 40, 1.1)
    moment = datetime(2026, 11, 7, 15, tzinfo=UTC)
    sailing = SailAlong(
        0.0,
        POLAR,
        [current, candidate],
        current,
        0.0,
        1,
        moment,
        leg_nm=10.0,
        sail_change_penalty_seconds=90,
    )
    assert sailing._earns_change(current, candidate, CALM, 0.0) is True
    sailing.sail_change_penalty_seconds = 0
    assert sailing._earns_change(current, candidate, CALM, 0.0) is True
    sailing.sail_change_penalty_seconds = 5000
    assert sailing._earns_change(current, candidate, CALM, 0.0) is False
    # Inside the margin no change is made, whatever the penalty.
    narrow = SailRule("Narrow", 0, 180, 0, 40, 1.09)
    sailing.sail_change_penalty_seconds = 1
    sailing.change_margin = 0.2
    assert sailing._earns_change(current, narrow, CALM, 0.0) is False
    # A current so strong the old sail cannot make ground: any faster sail is worth the change.
    sailing.change_margin = 0.0
    opposing = Conditions(
        wind_from_deg=90.0, wind_knots=10.0, current_set_deg=180.0, current_drift_knots=30.0
    )
    assert sailing._earns_change(current, candidate, opposing, 0.0) is True


def test_the_router_scales_the_polar_once_and_validates_the_tuning() -> None:
    starts = datetime(2026, 11, 7, 15, tzinfo=UTC)
    field = HeldField(CALM)
    full = route_course(MARKS, POLAR, field, DEFAULT_RULES, starts_at=starts, step_seconds=30)
    slower = route_course(
        MARKS,
        POLAR,
        field,
        DEFAULT_RULES,
        starts_at=starts,
        step_seconds=30,
        adjustment_factor=0.8,
    )
    assert slower.duration_seconds > full.duration_seconds
    with pytest.raises(ValueError, match=LABEL_ADJUSTMENT_FACTOR):
        route_course(MARKS, POLAR, field, DEFAULT_RULES, starts_at=starts, adjustment_factor=0.1)
    with pytest.raises(ValueError, match=LABEL_SAIL_CHANGE_PENALTY):
        route_course(
            MARKS,
            POLAR,
            field,
            DEFAULT_RULES,
            starts_at=starts,
            sail_change_penalty_seconds=-1,
        )


def test_a_type_can_be_posted_with_no_polar_data_and_is_refused_when_asked_for_cells() -> None:
    with pytest.raises(HTTPException) as caught:
        parsed_cells(BoatTypeIn(name="Empty"))
    assert caught.value.status_code == 400
    assert "no polar data" in caught.value.detail


def test_a_table_uploaded_from_a_boat_with_no_type_creates_its_type() -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        boat = BoatProfile.create("Loose", type_name="Custom 30")
        session.add(boat)
        session.flush()
        assert boat.boat_type_id is None
        table = store_on_hull(
            session,
            boat,
            "Loose table",
            "loose.csv",
            "measured",
            [(40.0, 10.0, 5.0), (90.0, 10.0, 6.0)],
        )
        assert table.name == "Loose table"
        assert boat.boat_type_id is not None
        assert session.get(BoatType, boat.boat_type_id).name == "Custom 30"


OLD_TABLES = """
CREATE TABLE boat_types (
    id INTEGER NOT NULL PRIMARY KEY,
    name VARCHAR(40) NOT NULL UNIQUE,
    loa_m FLOAT, beam_m FLOAT, draft_m FLOAT,
    source VARCHAR(240) NOT NULL,
    created_at DATETIME NOT NULL
);
CREATE TABLE boat_profiles (
    id INTEGER NOT NULL PRIMARY KEY,
    name VARCHAR(120) NOT NULL,
    type VARCHAR(40) NOT NULL,
    loa_m FLOAT, beam_m FLOAT, draft_m FLOAT,
    version INTEGER NOT NULL,
    created_at DATETIME NOT NULL
);
"""


def test_the_migration_adds_the_tuning_columns_and_links_from_the_type_name() -> None:
    engine = create_engine("sqlite:///:memory:")
    with engine.begin() as connection:
        for statement in OLD_TABLES.split(";"):
            if statement.strip():
                connection.execute(text(statement))
        connection.execute(
            text(
                "INSERT INTO boat_profiles (id, name, type, loa_m, beam_m, draft_m, version, "
                "created_at) VALUES "
                "(1, 'Lively', 'J/24', 7.3, 2.7, 1.2, 1, '2026-12-01'), "
                "(2, 'Twin', 'J/24', 7.5, 2.7, 1.2, 1, '2026-12-01')"
            )
        )
    added = add_boat_tuning_and_type_link(engine)
    assert "boat_profiles.adjustment_factor" in added
    assert "boat_profiles.boat_type_id[1]" in added
    assert "boat_profiles.boat_type_id[2]" in added
    assert add_boat_tuning_and_type_link(engine) == []
    with engine.connect() as connection:
        rows: dict[int, int | None] = dict(
            connection.execute(text("SELECT id, boat_type_id FROM boat_profiles")).all()
        )
        types = {
            row[0]: (row[1], row[2], row[3], row[4])
            for row in connection.execute(
                text("SELECT id, name, loa_m, beam_m, draft_m FROM boat_types")
            )
        }
        tuning = connection.execute(
            text(
                "SELECT adjustment_factor, change_margin, sail_change_penalty_seconds, "
                "tack_gybe_penalty_seconds FROM boat_profiles WHERE id = 1"
            )
        ).one()
    assert tuple(tuning) == (1.0, 0.02, 90, 15)
    assert rows[1] != rows[2]
    assert types[rows[1]][0] == "J/24" and types[rows[1]][1] == 7.3
    assert types[rows[2]][0] == "J/24 (Twin)" and types[rows[2]][1] == 7.5


def test_the_migration_leaves_a_store_with_no_boat_table_alone() -> None:
    engine = create_engine("sqlite:///:memory:")
    assert add_boat_tuning_and_type_link(engine) == []


def test_the_migration_links_a_boat_whose_type_already_exists() -> None:
    engine = create_engine("sqlite:///:memory:")
    with engine.begin() as connection:
        for statement in OLD_TABLES.split(";"):
            if statement.strip():
                connection.execute(text(statement))
        connection.execute(
            text(
                "INSERT INTO boat_types (id, name, loa_m, beam_m, draft_m, source, created_at) "
                "VALUES (1, 'J/24', 7.3, 2.7, 1.2, 'class', '2026-12-01')"
            )
        )
        connection.execute(
            text(
                "INSERT INTO boat_profiles (id, name, type, loa_m, beam_m, draft_m, version, "
                "created_at) VALUES (1, 'Lively', 'J/24', 7.3, 2.7, 1.2, 1, '2026-12-01')"
            )
        )
    added = add_boat_tuning_and_type_link(engine)
    assert added == [
        "boat_profiles.adjustment_factor",
        "boat_profiles.change_margin",
        "boat_profiles.sail_change_penalty_seconds",
        "boat_profiles.tack_gybe_penalty_seconds",
        "boat_profiles.boat_type_id",
        "boat_profiles.boat_type_id[1]",
    ]
    with engine.connect() as connection:
        assert (
            connection.execute(
                text("SELECT boat_type_id FROM boat_profiles WHERE id = 1")
            ).scalar_one()
            == 1
        )
    columns = {column["name"] for column in inspect(engine).get_columns("boat_profiles")}
    assert {"adjustment_factor", "boat_type_id"} <= columns


def test_the_migration_removes_nothing_on_a_fresh_store() -> None:
    application = create_app(Settings(environment="test"), url="sqlite:///:memory:")
    with TestClient(application) as client:
        boats = client.get("/v1/boats").json()
        assert {boat["type"] for boat in boats} == {"J/120", "San Juan 24", "Olson 25"}
        assert all(boat["boat_type_id"] is not None for boat in boats)
        assert boats[0]["adjustment_factor"] == 1.0
    application.state.session_factory.kw["bind"].dispose()


def test_a_plan_uses_the_boats_tuning_and_a_request_override_wins(client: TestClient) -> None:
    rig = _rig(client)
    boat_id = rig["boat"]["id"]
    first = client.post(f"/v1/legs/{rig['leg']['id']}/plans", json=_body(rig)).json()

    patched = client.patch(
        f"/v1/boats/{boat_id}",
        json={
            "adjustment_factor": 0.8,
            "change_margin": 0.03,
            "sail_change_penalty_seconds": 120,
            "tack_gybe_penalty_seconds": 30,
        },
    )
    assert patched.status_code == 200, patched.text
    slower = client.post(f"/v1/legs/{rig['leg']['id']}/plans", json=_body(rig)).json()
    assert slower["arrived_at"] > first["arrived_at"]

    saved = _save(client, rig)
    assert saved["inputs"]["tuning"] == {
        "adjustment_factor": 0.8,
        "change_margin": 0.03,
        "sail_change_penalty_seconds": 120,
        "tack_gybe_penalty_seconds": 30,
    }
    assert saved["model_note"] is None

    override = {**_body(rig), "adjustment_factor": 1.0, "change_margin": 0.02}
    restored = client.post(f"/v1/legs/{rig['leg']['id']}/plans", json=override).json()
    assert restored["arrived_at"] == first["arrived_at"]
    # The override is saved with the plan, never written back to the boat.
    assert client.get(f"/v1/boats/{boat_id}").json()["adjustment_factor"] == 0.8


def test_the_exports_print_the_effective_tuning(client: TestClient) -> None:
    rig = _rig(client)
    body = _body(rig)
    csv_text = client.post(f"/v1/legs/{rig['leg']['id']}/plans.csv", json=body).text
    assert (
        "# tuning: boat and sail age adjustment 1.00; crew sail-change time 90 s; "
        "tack/gybe time 15 s" in csv_text
    )
    gpx_text = client.post(f"/v1/legs/{rig['leg']['id']}/plans/gpx", json=body).text
    assert "boat and sail age adjustment 1.00; crew sail-change time 90 s" in gpx_text
    assert "tack/gybe time 15 s" in gpx_text
    pdf_bytes = client.post(f"/v1/legs/{rig['leg']['id']}/plans.pdf", json=body).content
    pdf_text = _pdf_text(pdf_bytes)
    assert "Boat and sail age adjustment 1.00" in pdf_text
    assert "Crew sail-change time 90 s" in pdf_text
    assert "Tack/gybe time 15 s" in pdf_text


def test_an_old_saved_plan_shows_the_model_note_and_the_old_values(client: TestClient) -> None:
    rig = _rig(client)
    saved = _save(client, rig)
    saved_id = saved["id"]
    # Rewrite the stored inputs as an old plan holds them: no tuning block, no model version.
    application = client.app
    with application.state.session_factory() as session:  # type: ignore[attr-defined]
        row = session.get(SavedPlan, saved_id)
        assert row is not None
        inputs: dict[str, Any] = dict(row.inputs)
        inputs.pop("tuning")
        inputs.pop("planning_model_version")
        inputs["change_margin"] = 0.025
        row.inputs = inputs
        session.commit()

    opened = client.get(f"/v1/saved-plans/{saved_id}").json()
    assert opened["model_note"] is not None
    assert "boat and sail age adjustment" in opened["model_note"]
    csv_text = client.get(f"/v1/saved-plans/{saved_id}/csv").text
    assert (
        "# tuning: boat and sail age adjustment 1.00; crew sail-change time 0 s; "
        "tack/gybe time 0 s" in csv_text
    )
    gpx_text = client.get(f"/v1/saved-plans/{saved_id}/gpx").text
    assert "boat and sail age adjustment 1.00; crew sail-change time 0 s" in gpx_text
    pdf_text = _pdf_text(client.get(f"/v1/saved-plans/{saved_id}/pdf").content)
    assert "Boat and sail age adjustment 1.00" in pdf_text
    assert "Crew sail-change time 0 s" in pdf_text
    assert "Tack/gybe time 0 s" in pdf_text
    assert DEFAULT_TUNING.adjustment_factor == 1.0
