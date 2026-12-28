"""The printable plan: a cockpit page, the plan behind it, and the margin actually used."""

from __future__ import annotations

import io
from dataclasses import replace
from datetime import UTC, datetime, timedelta

from pypdf import PdfReader

from app.evaluate import DepthPlan, DepthPlans, LegSailChange, Plan, PlannedLeg, Waypoint
from app.pdf import PlanSource, format_margin, mark_symbol_label, pdf_document

START = datetime(2026, 11, 7, 16, 0, tzinfo=UTC)
MARKS = (("Start", 48.5, -122.9), ("Peapod Rocks", 48.6, -122.8), ("Finish", 48.55, -122.75))


def _leg(
    index: int,
    *,
    sail: str = "Genoa 4",
    outside: bool = False,
    warnings: tuple[str, ...] = (),
) -> PlannedLeg:
    """One leg of a three-mark plan, with the numbers a real one carries."""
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
        sail=sail,
        outside_range=outside,
        started_at=START + timedelta(minutes=50 * (index - 1)),
        arrived_at=START + timedelta(minutes=50 * index),
        warnings=warnings,
    )


def _plan(*legs: PlannedLeg, warnings: tuple[str, ...] = ()) -> Plan:
    """A plan built from the given legs, with totals that follow from them."""
    return Plan(
        course_kind="verified",
        legs=legs,
        distance_nm=sum(leg.distance_nm for leg in legs),
        duration_seconds=(legs[-1].arrived_at - legs[0].started_at).total_seconds(),
        arrived_at=legs[-1].arrived_at,
        warnings=warnings,
    )


def _source(**overrides: object) -> PlanSource:
    """The provenance a plan from the run page would carry, with anything a test needs changed."""
    base = PlanSource(
        boat_name="Margaret II",
        boat_dimensions="LOA 12.09 m, beam 3.65 m, draft 2.13 m",
        course_name="Day one",
        course_kind="verified",
        course_version=3,
        polar_name="J/120 generic",
        polar_source="WindRegatta class page, imported 2026-12-05",
        polar_confidence="generic",
        wind_from_deg=210.0,
        wind_knots=12.0,
        current_set_deg=15.0,
        current_drift_knots=0.6,
        time_zone="America/Los_Angeles",
        change_margin=0.075,
        generated_at=datetime(2026, 11, 6, 21, 30, tzinfo=UTC),
        rounding=("port", None, "starboard"),
    )
    return replace(base, **overrides)  # type: ignore[arg-type]  # only PlanSource fields


def _pages(document: bytes) -> list[str]:
    """The text of each page, whitespace collapsed so a wrapped cell still matches a phrase."""
    reader = PdfReader(io.BytesIO(document))
    return [" ".join((page.extract_text() or "").split()) for page in reader.pages]


def _text(document: bytes) -> str:
    return " ".join(_pages(document))


def test_the_cockpit_sheet_is_page_one_and_the_plan_follows() -> None:
    """A crew tears off page 1; everything it needs while racing is on it, and only on it."""
    pages = _pages(pdf_document(_plan(_leg(1), _leg(2)), MARKS, _source()))

    assert len(pages) >= 2
    assert "SAIL PLAN" in pages[0]
    assert "WP01" in pages[0] and "WP02" in pages[0] and "WP03" in pages[0]
    assert "Summary" not in pages[0]
    assert "SAIL PLAN" not in " ".join(pages[1:])


def test_the_cockpit_page_holds_every_waypoint_and_sail() -> None:
    """Waypoint sequence and sail changes only, in that order, with the times on it."""
    cockpit = _pages(pdf_document(_plan(_leg(1), _leg(2)), MARKS, _source()))[0]

    assert "Peapod Rocks" in cockpit
    assert "Finish" in cockpit
    assert "Genoa 4" in cockpit
    assert "07:00" in cockpit or "08:00" in cockpit


def test_the_margin_printed_is_the_one_the_request_used() -> None:
    """Never a default the plan did not use: 7.5% on the cockpit page and beside the schedule."""
    document = pdf_document(_plan(_leg(1), _leg(2)), MARKS, _source(change_margin=0.075))
    pages = _pages(document)

    assert "change margin 7.5%" in pages[0]
    assert "7.5%" in _text(document)
    assert "Sail-change margin" in _text(document)
    assert "2%" not in pages[0]


def test_a_polar_with_no_source_is_printed_as_source_not_given() -> None:
    """SCRUM-1040: an empty line reads in words, not as a gap after `source:`."""
    text = _text(pdf_document(_plan(_leg(1), _leg(2)), MARKS, _source(polar_source="")))

    assert "source: source not given" in text


def test_the_default_margin_prints_as_two_per_cent() -> None:
    """The parameter's default is 0.02, and the sheet says 2%, not 0.02 or 2.0%."""
    pages = _pages(pdf_document(_plan(_leg(1), _leg(2)), MARKS, _source(change_margin=0.02)))
    assert "change margin 2%" in pages[0]


def test_margin_formatting_drops_float_noise_but_keeps_the_value() -> None:
    """`0.075 * 100` is 7.500000000000001; the sheet must not say so."""
    assert format_margin(0.075) == "7.5%"
    assert format_margin(0.02) == "2%"
    assert format_margin(0.033) == "3.3%"
    assert format_margin(0.0) == "0%"


def test_a_flagged_leg_is_marked_and_explained_on_the_sheet() -> None:
    """A leg that needs a tack as drawn is visible on both pages, never dropped."""
    warning = "leg 2 (WP02 - WP03): no polar data at 37 TWA in 12.0 kn - needs a tack as drawn"
    plan = _plan(_leg(1), _leg(2, outside=True, warnings=(warning,)), warnings=(warning,))
    document = pdf_document(plan, MARKS, _source())
    pages = _pages(document)

    assert "this leg is flagged" in pages[0]
    assert "Warnings" in _text(document)
    assert "needs a tack as drawn" in _text(document)


def test_a_sail_change_is_marked_where_it_happens() -> None:
    """Only the change is asterisked; the leg that keeps its sail is not."""
    cockpit = _pages(
        pdf_document(_plan(_leg(1), _leg(2, sail="Spinnaker light")), MARKS, _source())
    )[0]
    assert "*" in cockpit
    assert "Spinnaker light" in cockpit


def test_a_change_inside_a_leg_is_named_under_the_cockpit_table() -> None:
    """A mid-leg change has no waypoint, so the note names the leg's mark and the miles past it."""
    leg = replace(
        _leg(1),
        sail_changes=(
            LegSailChange(
                sail="Main + Spinnaker light",
                distance_nm=2.4,
                from_seconds=1200.0,
                latitude=48.52,
                longitude=-122.87,
            ),
        ),
    )
    cockpit = _pages(pdf_document(_plan(leg, _leg(2)), MARKS, _source()))[0]

    assert "WP01 +2.4 nm: Main + Spinnaker light" in cockpit
    assert "sail changes on this leg" in cockpit


def test_every_waypoint_label_in_the_plan_is_on_the_sheet() -> None:
    """The map, the GPX, the CSV and the paper use one numbering, so a label cannot go missing."""
    plan = _plan(_leg(1), _leg(2))
    text = _text(pdf_document(plan, MARKS, _source()))

    for leg in plan.legs:
        assert leg.from_waypoint in text
        assert leg.to_waypoint in text


def test_an_unverified_course_says_the_crew_has_not_confirmed_it() -> None:
    """`official` is not a promise the track was checked; the sheet carries that, not a footnote."""
    plan = _plan(_leg(1), _leg(2))
    official = Plan(
        course_kind="official",
        legs=plan.legs,
        distance_nm=plan.distance_nm,
        duration_seconds=plan.duration_seconds,
        arrived_at=plan.arrived_at,
        warnings=("the course is official, not verified by the crew",),
    )
    text = _text(pdf_document(official, MARKS, _source(course_kind="official", rounding=())))

    assert "has not confirmed this course" in text
    assert "No rounding instruction" in text


def test_a_measured_polar_is_named_as_a_measurement() -> None:
    """A certificate and a seed must not read the same on paper."""
    text = _text(
        pdf_document(
            _plan(_leg(1), _leg(2)),
            MARKS,
            _source(
                polar_name="ORC certificate",
                polar_source="ORC 2026 certificate PDF",
                polar_confidence="measured",
            ),
        )
    )
    assert "ORC certificate" in text
    assert "a table carried from the boat's certificate" in text
    assert "NOT a measurement" not in text


def test_a_seeded_or_estimated_polar_is_not_a_measurement() -> None:
    """The generic seed is loud about what it is, on paper as on screen."""
    text = _text(pdf_document(_plan(_leg(1), _leg(2)), MARKS, _source()))
    assert "NOT a measurement" in text
    assert "entered by hand" in text
    assert "WindRegatta class page" in text


def test_the_sheet_carries_its_generation_time() -> None:
    """Every number names a source; the sheet itself names when it was written."""
    text = _text(pdf_document(_plan(_leg(1), _leg(2)), MARKS, _source()))
    assert "2026-11-06T21:30:00Z" in text
    assert "Sources and times" in text


def test_a_machine_without_the_zone_database_says_utc() -> None:
    """Falling back to UTC silently would print the wrong hour under the right label."""
    text = _text(pdf_document(_plan(_leg(1), _leg(2)), MARKS, _source(time_zone="Mars/Olympus")))
    assert "Mars/Olympus unavailable here" in text


def _long_leg(index: int) -> PlannedLeg:
    """A leg of a course longer than the sample: its own marks and its own labels."""
    return PlannedLeg(
        index=index,
        from_waypoint=f"WP{index:02d}",
        to_waypoint=f"WP{index + 1:02d}",
        from_mark=f"Mark {index - 1}",
        to_mark=f"Mark {index}",
        bearing_deg=55.0,
        distance_nm=1.2,
        twa_deg=95.0,
        tws_knots=12.0,
        wind_from_deg=205.0,
        current_set_deg=14.0,
        current_drift_knots=0.58,
        boat_speed_knots=7.4,
        ground_speed_knots=7.4,
        sail="Genoa 2",
        outside_range=False,
        started_at=START + timedelta(minutes=10 * (index - 1)),
        arrived_at=START + timedelta(minutes=10 * index),
    )


def test_a_plan_sampled_per_leg_says_so_instead_of_claiming_one_reading() -> None:
    """A series walked leg by leg is a different promise from one reading held for the plan."""
    text = _text(
        pdf_document(
            _plan(_leg(1), _leg(2)),
            MARKS,
            _source(
                conditions_source="NOAA HRRR (3 km) via Open-Meteo",
                conditions_mode="forecast",
                conditions_retrieved_at=datetime(2026, 11, 6, 21, 30, tzinfo=UTC),
                conditions_per_leg=True,
            ),
        )
    )
    assert "read from that series at the boat's own place and time" in text
    assert "sampled at the boat's place and time" in text
    assert "one reading of that series at the start time" not in text
    # The vector is the gun reading, and the sheet says so instead of implying the whole plan.
    assert "Conditions at the start" in text
    assert "Start reading" in text
    assert "not the weather for the plan" in text
    assert "One wind vector and one current vector apply to the whole plan" not in text
    # The sampled values travel with the leg, not only as TWS and TWA.
    assert "205°" in text
    assert "0.58 kn" in text


def test_a_sheet_prints_the_models_data_date_or_says_there_is_none() -> None:
    """The data date is the model's own run time, not when the plan asked (SCRUM-1106)."""
    dated = _text(
        pdf_document(
            _plan(_leg(1), _leg(2)),
            MARKS,
            _source(
                conditions_source="NOAA HRRR (3 km) via Open-Meteo",
                conditions_mode="forecast",
                conditions_retrieved_at=datetime(2026, 11, 6, 21, 30, tzinfo=UTC),
                conditions_model_run_at=datetime(2026, 11, 6, 18, 0, tzinfo=UTC),
            ),
        )
    )
    assert "data date" in dated
    assert "gives no data date" not in dated

    undated = _text(
        pdf_document(
            _plan(_leg(1), _leg(2)),
            MARKS,
            _source(
                conditions_source="NOAA HRRR (3 km) via Open-Meteo",
                conditions_mode="forecast",
                conditions_retrieved_at=datetime(2026, 11, 6, 21, 30, tzinfo=UTC),
            ),
        )
    )
    assert "gives no data date" in undated
    # The retrieval time is not passed off as the model's own run.
    assert "data date 2026-11-06T21:30:00Z" not in undated


def test_a_hand_entered_plan_does_not_claim_a_start_reading() -> None:
    """With one typed vector there is no series to sample, and the sheet names it for the plan."""
    text = _text(pdf_document(_plan(_leg(1), _leg(2)), MARKS, _source()))
    assert "Conditions at the start" not in text
    assert "Start reading" not in text
    assert "One wind vector and one current vector apply to the whole plan" in text


def test_a_long_course_keeps_every_mark_on_paper() -> None:
    """Past fourteen marks the type shrinks and the table spills rather than losing a mark."""
    marks = tuple((f"Mark {index}", 48.5 + index * 0.01, -122.9) for index in range(25))
    legs = tuple(_long_leg(index) for index in range(1, 25))
    document = pdf_document(_plan(*legs), marks, _source(rounding=()))
    text = _text(document)

    for index in range(1, 26):
        assert f"WP{index:02d}" in text
    assert len(PdfReader(io.BytesIO(document)).pages) >= 2


def test_the_symbol_labels_are_the_chart_keys_words() -> None:
    """The paper uses the same symbol words as the chart key (SCRUM-1423)."""
    assert mark_symbol_label("round", "port") == "round to port (red triangle)"
    assert mark_symbol_label("round", "starboard") == "round to starboard (green square)"
    assert mark_symbol_label("round", None) == "no side (neutral circle)"
    assert mark_symbol_label("start", None) == "Start line with flag"
    assert mark_symbol_label("finish", None) == "Finish line with checkered flag"
    assert mark_symbol_label("log", None) == "Log line with clock"


def test_the_pdf_prints_mark_symbols_waypoint_symbols_and_the_depth_warning() -> None:
    """Marks carry role/side symbols, waypoints circle/star/lock, and the alternate warns."""
    warning = (
        "The course could be finished 00:10 sooner, but the track touches areas not covered by "
        "existing reference data."
    )
    marks = (
        ("Start", 48.5, -122.9, "none", "start"),
        ("Peapod Rocks", 48.6, -122.8, "port", "round"),
        ("Finish", 48.55, -122.75, "none", "finish"),
    )
    plan = replace(
        _plan(_leg(1), _leg(2)),
        waypoints=(
            Waypoint("WP01", 48.5, -122.9, "start", 0),
            Waypoint("WP04", 48.56, -122.84, "sail_change", 1),
            Waypoint("U1", 48.58, -122.82, "user", 2, True),
        ),
        depth_plans=DepthPlans(
            baseline=DepthPlan(3600.0),
            alternate=DepthPlan(3000.0, message=warning, warning=True),
            shown="alternate",
        ),
    )
    source = _source(rounding=("none", "port", None), roles=("start", "round", "finish"))
    document = pdf_document(plan, marks, source)
    pages = _pages(document)
    text = " ".join(pages)

    assert "round to port (red triangle)" in text
    assert "Start line with flag" in text
    assert "Finish line with checkered flag" in text
    assert "Sail change (star)" in text
    assert "Waypoint (circle)" in text
    assert "user-moved (lock)" in text
    assert warning in pages[0]
    assert warning in text
