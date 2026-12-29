"""The plan on paper: a cockpit sheet first, then the full plan behind it.

One download, two documents. The crew prints one file and tears the first page off: page 1 is what
a helm needs while racing — the waypoints in order, when to arrive, what to fly — sized and coloured
to read in sunlight. Everything the decision needs afterwards follows on later pages: the conditions
and where they came from, the polar and whether it is a measurement, the rounding instructions, the
segments and the assumptions.

**The margin is printed, not assumed.** A schedule that suppressed a sail change because of a 7.5%
threshold looks identical to one planned with 2% unless the sheet says which one it was, so the
value the request carried is printed on the cockpit page and beside the schedule.

**Warnings are on the sheet, not only in the JSON.** A leg off the polar's grid, or closer to the
wind than the boat can hold, is marked in its row and spelled out below the table, because the paper
is what someone sails from.
"""

from __future__ import annotations

import io
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta, tzinfo
from typing import TYPE_CHECKING
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import (
    Flowable,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.exports import (
    Mark,
    depth_warning,
    format_number,
    format_time,
    mark_details,
    polar_source_text,
    waypoint_labels,
)

if TYPE_CHECKING:
    from app.evaluate import Plan

PAGE_MARGIN = 16 * mm
CONTENT_WIDTH = A4[0] - 2 * PAGE_MARGIN

# The cockpit page grows a row per mark, so its type shrinks with the course to stay on one side of
# A4. The limits follow the row height (about 1.65 x the size with padding) and the 215 mm
# under the title block: six marks print at 15 pt and are read from the rail, fourteen at 8.5 pt at
# arm's length. Past fourteen a course is not a cockpit sheet, and the table continues overleaf
# rather than being cut: losing a mark off a race sheet is worse than a second page.
_COCKPIT_SIZES = ((6, 15.0), (8, 14.0), (10, 11.0), (14, 8.5))
_COCKPIT_SMALL = 8.0


@dataclass(frozen=True)
class PlanSource:
    """Where every number on the sheet came from, handed in rather than looked up.

    The renderer stays a pure function of its arguments, which is what lets a test build a plan and
    a source without a database. `rounding` is one entry per mark, in the course's order.
    """

    boat_name: str
    boat_dimensions: str
    course_name: str
    course_kind: str
    course_version: int
    polar_name: str
    polar_source: str
    polar_confidence: str
    wind_from_deg: float
    wind_knots: float
    current_set_deg: float
    current_drift_knots: float
    time_zone: str
    change_margin: float
    generated_at: datetime
    rounding: tuple[str | None, ...] = ()
    # Each mark's role (SCRUM-1424), in the course's order; absent, the mark's name is read.
    roles: tuple[str | None, ...] = ()
    # The other effective tuning values (SCRUM-1206). Old saved plans read 1.00 and 0/0 and print
    # those; a fresh plan prints the boat's own or the request's override.
    adjustment_factor: float = 1.0
    sail_change_penalty_seconds: int = 0
    tack_gybe_penalty_seconds: int = 0
    # Left out, the sheet says the conditions were typed. Supplied, it prints the source, the mode,
    # the retrieval time and the model's resolution, because a plan built on an archived forecast
    # and one built on numbers somebody guessed are different documents.
    conditions_source: str | None = None
    conditions_mode: str | None = None
    conditions_detail: str | None = None
    conditions_retrieved_at: datetime | None = None
    # The model's own run or data time, when the source published one (SCRUM-1106). Left out, the
    # sheet says the model gives no data date rather than printing the retrieval time as one.
    conditions_model_run_at: datetime | None = None
    conditions_resolution_km: float | None = None
    # True when the plan sampled the series at each leg instead of holding one reading at the gun.
    conditions_per_leg: bool = False


def format_margin(margin: float) -> str:
    """The margin as a person reads it: `7.5%`, `2%`, never a rounded default.

    Floats make `0.075 * 100` into `7.500000000000001`; rounding to hundredths of a percent before
    formatting keeps that out of the sheet without changing the value that was used.
    """
    return f"{round(margin * 100, 2):g}%"


def mark_symbol_label(role: str, side: str | None) -> str:
    """The symbol's words on paper, the same key the chart uses (SCRUM-1423)."""
    if role == "start":
        return "Start line with flag"
    if role == "finish":
        return "Finish line with checkered flag"
    if role == "log":
        return "Log line with clock"
    if side == "port":
        return "round to port (red triangle)"
    if side == "starboard":
        return "round to starboard (green square)"
    return "no side (neutral circle)"


def _mark_role(mark: Mark, position: int, source: PlanSource) -> str:
    """The mark's role from the sheet source, else from the mark itself."""
    if position < len(source.roles) and source.roles[position] in (
        "round",
        "start",
        "finish",
        "log",
    ):
        return str(source.roles[position])
    return mark_details(mark).role


def _mark_side(mark: Mark, position: int, source: PlanSource, role: str) -> str | None:
    """Only a rounded mark carries a side; the source's side wins over an older tuple."""
    if role != "round":
        return None
    if position < len(source.rounding) and source.rounding[position] in ("port", "starboard"):
        return str(source.rounding[position])
    return mark_details(mark).side


def pdf_document(plan: Plan, marks: Sequence[Mark], source: PlanSource) -> bytes:
    """Render the plan as one PDF: the cockpit sheet, then the plan it was cut from."""
    zone, zone_label = _zone(source.time_zone)
    styles = _styles()
    buffer = io.BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=PAGE_MARGIN,
        rightMargin=PAGE_MARGIN,
        topMargin=PAGE_MARGIN,
        bottomMargin=PAGE_MARGIN + 7 * mm,
        title=f"Sail plan - {source.course_name}",
        author=source.boat_name,
        subject="Race plan for the cockpit",
    )
    story = [
        *_cockpit(plan, marks, source, zone, zone_label, styles),
        PageBreak(),
        *_full_plan(plan, marks, source, zone, zone_label, styles),
    ]
    footer = _footer(source, zone_label)
    document.build(story, onFirstPage=footer, onLaterPages=footer)
    return buffer.getvalue()


def _cockpit(
    plan: Plan,
    marks: Sequence[Mark],
    source: PlanSource,
    zone: tzinfo,
    zone_label: str,
    styles: dict[str, ParagraphStyle],
) -> list[Flowable]:
    """Page 1: waypoints, arrivals and the sail to fly, in the largest type that fits."""
    details = [mark_details(mark) for mark in marks]
    labels = waypoint_labels([mark.name for mark in details])
    size = _cockpit_size(len(marks))
    story: list[Flowable] = [
        Paragraph("SAIL PLAN", styles["cockpit_brand"]),
        Paragraph(_escape(source.course_name.upper()), styles["cockpit_title"]),
        Paragraph(
            f"{_escape(source.boat_name)} &nbsp;·&nbsp; start "
            f"{_clock(plan.legs[0].started_at, zone)} &nbsp;·&nbsp; "
            f"change margin {format_margin(source.change_margin)}",
            styles["cockpit_fact"],
        ),
        Paragraph(f"Times: {_escape(zone_label)}", styles["cockpit_note"]),
        Spacer(1, 4 * mm),
    ]

    head = ["WP", "Mark", "Arrive", "Sail", "!"]
    rows: list[list[Flowable]] = [
        [Paragraph(cell, _cockpit_cell(size, head=True)) for cell in head]
    ]
    for position, (label, mark) in enumerate(zip(labels, details, strict=True)):
        name = mark.name
        if position == 0:
            leg = plan.legs[0]
            arrival, sail, changed = leg.started_at, leg.sail, False
        else:
            leg = plan.legs[position - 1]
            arrival, sail = leg.arrived_at, leg.sail
            # A leg that changes sail after it starts is a change too (SCRUM-1104), even though
            # the row's sail is the one it started with.
            changed = (position > 1 and sail != plan.legs[position - 2].sail) or bool(
                leg.sail_changes
            )
        flagged = leg.outside_range or bool(leg.warnings)
        rows.append(
            [
                Paragraph(label, _cockpit_cell(size, bold=True)),
                Paragraph(_escape(name), _cockpit_cell(size)),
                Paragraph(_clock(arrival, zone), _cockpit_cell(size)),
                Paragraph(
                    f"{'<b>' if changed else ''}{_escape(sail)}{'</b> *' if changed else ''}",
                    _cockpit_cell(size),
                ),
                Paragraph("!" if flagged else "", _cockpit_cell(size)),
            ]
        )

    # The WP and Sail columns must hold their longest word at 15 pt without breaking it: a wrapped
    # label reads as `WP0 2` and a split sail as `Spinna ker`, and every comparison against the GPX
    # and the CSV then fails on text that is right on paper.
    table = Table(rows, colWidths=[20 * mm, 76 * mm, 42 * mm, 30 * mm, 10 * mm], repeatRows=1)
    table.setStyle(_cockpit_table_style(size))
    story.append(table)

    notes = ["* sail changes on this leg"]
    for leg in plan.legs:
        for change in leg.sail_changes:
            # A change inside a leg has no waypoint of its own, so the note names the leg's mark
            # and the miles past it, and the clock is the one the sheet's times use.
            at = leg.started_at + timedelta(seconds=change.from_seconds)
            notes.append(
                f"{labels[leg.index - 1]} +{change.distance_nm:.1f} nm: {change.sail} "
                f"at {_clock(at, zone)}"
            )
    if any(leg.warnings or leg.outside_range for leg in plan.legs):
        notes.append("! this leg is flagged; the reason is on the plan's warning page")
    warning = depth_warning(plan)
    if warning is not None:
        notes.append(f"! depth warning: {warning}")
    story.append(Spacer(1, 3 * mm))
    for note in notes:
        story.append(Paragraph(_escape(note), styles["cockpit_note"]))
    return story


def _full_plan(
    plan: Plan,
    marks: Sequence[Mark],
    source: PlanSource,
    zone: tzinfo,
    zone_label: str,
    styles: dict[str, ParagraphStyle],
) -> list[Flowable]:
    """Pages 2 on: the summary, the conditions, the waypoints, the segments and the sources."""
    labels = waypoint_labels([mark_details(mark).name for mark in marks])
    body = styles["body"]
    story: list[Flowable] = [
        Paragraph(f"Sail plan — {_escape(source.course_name)}", styles["title"]),
        Paragraph(
            "Everything on these pages comes from the course as drawn and the conditions recorded "
            "below. Nothing here was measured on the water.",
            styles["lede"],
        ),
        Spacer(1, 3 * mm),
        Paragraph("Summary", styles["heading"]),
        _summary(plan, source, zone, styles),
        Paragraph(
            "Conditions at the start" if source.conditions_per_leg else "Conditions",
            styles["heading"],
        ),
        Paragraph(_conditions_vector(source), body),
        Paragraph(_conditions_note(source), styles["note"]),
        Spacer(1, 3 * mm),
        Paragraph("Waypoints", styles["heading"]),
        _waypoints(plan, marks, labels, source, zone, styles),
        Paragraph("Plan waypoints", styles["heading"]),
        _plan_waypoints(plan, styles),
        Paragraph("Segment sail plan", styles["heading"]),
        _segments(plan, labels, zone, styles),
    ]

    depth_note = depth_warning(plan)
    if depth_note is not None:
        story.append(Paragraph("Depth warning", styles["heading"]))
        story.append(Paragraph(f"! {_escape(depth_note)}", styles["warning"]))
    if plan.warnings:
        story.append(Paragraph("Warnings", styles["heading"]))
        for warning in plan.warnings:
            story.append(Paragraph(f"! {_escape(warning)}", styles["warning"]))

    story.extend(
        [
            Paragraph("Assumptions", styles["heading"]),
            *_bullets(
                [
                    "The track is the course as drawn: this plan does not optimise the route.",
                    "Current is resolved along each leg's bearing only; set across the track is "
                    "not steered against, because nothing here steers.",
                    "The polar is interpolated bilinearly between its points and held at the "
                    "nearest edge outside them; a leg off the grid keeps that edge speed and is "
                    "flagged.",
                    "A sail changes only when the next one beats the one in force by more than "
                    f"the change margin of {format_margin(source.change_margin)}.",
                    (
                        "Wind and current are read at the boat's own place and time at every "
                        "step of the walk (SCRUM-1103), and the sail is chosen at each step "
                        "(SCRUM-1104), so a change inside a leg is on this sheet in the notes "
                        "under the cockpit table."
                        if source.conditions_per_leg
                        else "One wind vector and one current vector apply to the whole plan; "
                        "the weather along the track varies and this plan does not vary with it."
                    ),
                ],
                body,
            ),
            Paragraph("Sources and times", styles["heading"]),
            *_bullets(_sources(plan, source, labels), body),
        ]
    )
    return story


def _summary(
    plan: Plan,
    source: PlanSource,
    zone: tzinfo,
    styles: dict[str, ParagraphStyle],
) -> Table:
    """The one table a person reads first: who, where, on what, how fast, how long."""
    rows = [
        ("Boat", f"{_escape(source.boat_name)} — {_escape(source.boat_dimensions)}"),
        (
            "Course",
            f"{_escape(source.course_name)} ({_escape(source.course_kind)}, "
            f"version {source.course_version})",
        ),
        (
            "Polar",
            f"{_escape(source.polar_name)} — {_escape(source.polar_confidence)}, "
            f"source: {_escape(polar_source_text(source.polar_source))}",
        ),
        ("Sail-change margin", f"{format_margin(source.change_margin)} — printed as used"),
        (
            "Boat and sail age adjustment",
            f"{format_number(source.adjustment_factor, 2)} — applied to the polar",
        ),
        ("Crew sail-change time", f"{source.sail_change_penalty_seconds} s"),
        ("Tack/gybe time", f"{source.tack_gybe_penalty_seconds} s"),
        ("Start", _clock(plan.legs[0].started_at, zone)),
        ("Finish", _clock(plan.arrived_at, zone)),
        ("Distance", f"{format_number(plan.distance_nm, 2)} nm over {len(plan.legs)} legs"),
        ("Elapsed", _elapsed(plan.duration_seconds)),
    ]
    if plan.depth_plans.shown is not None:
        depth_value = str(plan.depth_plans.shown)
        depth_note = depth_warning(plan)
        if depth_note is not None:
            depth_value += f" — warning: {depth_note}"
        rows.append(("Depth plan", _escape(depth_value)))
    data = [
        [Paragraph(f"<b>{key}</b>", styles["cell"]), Paragraph(value, styles["cell"])]
        for key, value in rows
    ]
    table = Table(data, colWidths=[42 * mm, CONTENT_WIDTH - 42 * mm])
    table.setStyle(_plan_table_style())
    return table


def _waypoints(
    plan: Plan,
    marks: Sequence[Mark],
    labels: Sequence[str],
    source: PlanSource,
    zone: tzinfo,
    styles: dict[str, ParagraphStyle],
) -> Table:
    """One row per mark, with its symbol, rounding instruction and ETA."""
    head = ["ID", "Mark", "Symbol", "Latitude", "Longitude", "Rounding", "Arrive"]
    data: list[list[Flowable]] = [[Paragraph(cell, styles["head"]) for cell in head]]
    times = [plan.legs[0].started_at, *(leg.arrived_at for leg in plan.legs)]
    for position, (label, mark) in enumerate(zip(labels, marks, strict=True)):
        details = mark_details(mark)
        role = _mark_role(mark, position, source)
        side = _mark_side(mark, position, source, role)
        symbol = mark_symbol_label(role, side)
        data.append(
            [
                Paragraph(label, styles["cell"]),
                Paragraph(_escape(details.name), styles["cell"]),
                Paragraph(_escape(symbol), styles["cell"]),
                Paragraph(f"{details.latitude:.5f}", styles["cell"]),
                Paragraph(f"{details.longitude:.5f}", styles["cell"]),
                Paragraph(f"leave to {_escape(side)}" if side else "—", styles["cell"]),
                Paragraph(_clock(times[position], zone), styles["cell"]),
            ]
        )
    table = Table(
        data,
        colWidths=[14 * mm, 28 * mm, 42 * mm, 22 * mm, 22 * mm, 26 * mm, 24 * mm],
        repeatRows=1,
    )
    table.setStyle(_plan_table_style())
    return table


def _plan_waypoints(plan: Plan, styles: dict[str, ParagraphStyle]) -> Flowable:
    """One row per plan waypoint, with a circle or star and the user-moved lock."""
    if not plan.waypoints:
        return Paragraph("No plan waypoints.", styles["note"])
    head = ["Symbol", "ID", "Kind", "Position", "Lock"]
    data: list[list[Flowable]] = [[Paragraph(cell, styles["head"]) for cell in head]]
    for waypoint in sorted(plan.waypoints, key=lambda item: (item.order, item.id)):
        symbol = "Sail change (star)" if waypoint.kind == "sail_change" else "Waypoint (circle)"
        lock = "user-moved (lock)" if waypoint.user_moved else ""
        data.append(
            [
                Paragraph(_escape(symbol), styles["cell"]),
                Paragraph(_escape(waypoint.id), styles["cell"]),
                Paragraph(_escape(waypoint.kind), styles["cell"]),
                Paragraph(
                    f"{waypoint.latitude:.5f}, {waypoint.longitude:.5f}",
                    styles["cell"],
                ),
                Paragraph(lock, styles["cell"]),
            ]
        )
    table = Table(
        data,
        colWidths=[38 * mm, 22 * mm, 28 * mm, 54 * mm, 36 * mm],
        repeatRows=1,
    )
    table.setStyle(_plan_table_style())
    return table


def _segments(
    plan: Plan,
    labels: Sequence[str],
    zone: tzinfo,
    styles: dict[str, ParagraphStyle],
) -> Table:
    """One row per leg: the numbers it was sailed on, the sail chosen and where it ends."""
    head = ["Leg", "Route", "Wind", "TWS", "TWA", "Current", "BS", "GS", "Sail", "Arrive", "!"]
    data: list[list[Flowable]] = [[Paragraph(cell, styles["head"]) for cell in head]]
    for leg in plan.legs:
        data.append(
            [
                Paragraph(str(leg.index), styles["cell"]),
                Paragraph(f"{labels[leg.index - 1]} - {labels[leg.index]}", styles["cell"]),
                Paragraph(f"{format_number(leg.wind_from_deg, 0)}°", styles["cell"]),
                Paragraph(f"{format_number(leg.tws_knots, 1)} kn", styles["cell"]),
                Paragraph(f"{format_number(leg.twa_deg, 0)}°", styles["cell"]),
                Paragraph(
                    f"{format_number(leg.current_set_deg, 0)}° · "
                    f"{format_number(leg.current_drift_knots, 2)} kn",
                    styles["cell"],
                ),
                Paragraph(f"{format_number(leg.boat_speed_knots)} kn", styles["cell"]),
                Paragraph(f"{format_number(leg.ground_speed_knots)} kn", styles["cell"]),
                Paragraph(_escape(leg.sail), styles["cell"]),
                Paragraph(_clock(leg.arrived_at, zone), styles["cell"]),
                Paragraph("!" if leg.outside_range or leg.warnings else "", styles["cell"]),
            ]
        )
    table = Table(
        data,
        colWidths=[
            9 * mm,
            27 * mm,
            12 * mm,
            13 * mm,
            12 * mm,
            27 * mm,
            13 * mm,
            13 * mm,
            27 * mm,
            18 * mm,
            7 * mm,
        ],
        repeatRows=1,
    )
    table.setStyle(_plan_table_style())
    return table


def _sources(plan: Plan, source: PlanSource, labels: Sequence[str]) -> list[str]:
    """One line per number's origin, closing with when this sheet was written."""
    confidence = source.polar_confidence
    measurement = (
        "a table carried from the boat's certificate or a sailmaker's figures"
        if confidence == "measured"
        else "NOT a measurement: a class seed or a parametric estimate"
    )
    rounded = [
        f"{label} to {side}" for label, side in zip(labels, source.rounding, strict=False) if side
    ]
    course_note = (
        " Confirmed by the crew on the map."
        if plan.course_kind == "verified"
        else " The crew has not confirmed this course: the plan follows a track nobody verified."
    )
    return [
        f"Polar: {source.polar_name}, source: {polar_source_text(source.polar_source)} "
        f"(confidence: {confidence}) — {measurement}.",
        f"Course: {source.course_name}, {source.course_kind} course, version "
        f"{source.course_version}.{course_note}"
        + (
            f" Rounding: {'; '.join(rounded)}."
            if rounded
            else " No rounding instruction was given for any mark."
        ),
        _source_of_conditions(source),
        "Times: shown in the event's zone; every time is stored and exported as UTC.",
        f"Plan generated {format_time(source.generated_at)} (UTC) from an evaluation of the course "
        "above; nothing was measured on the water.",
    ]


def _conditions_vector(source: PlanSource) -> str:
    """The wind and current this sheet names, labelled as the gun reading when legs were sampled.

    A fetched series is walked leg by leg, so this block is the reading at the start and nothing
    more. Printing it under a bare "Conditions" heading would let a reader take it for the weather
    the whole plan assumed, which is exactly what the leg-by-leg schedule does not do.
    """
    if not source.conditions_per_leg:
        return (
            f"Wind from {format_number(source.wind_from_deg, 0)}° true at "
            f"{format_number(source.wind_knots, 1)} kn; current setting "
            f"{format_number(source.current_set_deg, 0)}° true at "
            f"{format_number(source.current_drift_knots, 2)} kn."
        )
    return (
        "<b>Start reading</b> — the wind and current at the gun, not the weather for the plan. "
        f"Wind from {format_number(source.wind_from_deg, 0)}° true at "
        f"{format_number(source.wind_knots, 1)} kn; current setting "
        f"{format_number(source.current_set_deg, 0)}° true at "
        f"{format_number(source.current_drift_knots, 2)} kn. Each leg is sampled from the series "
        "at its own start; the segment sail plan below prints that leg's own wind direction, "
        "current, TWS and TWA."
    )


def _conditions_note(source: PlanSource) -> str:
    """The paragraph that says where the weather came from, or that nobody knows."""
    if source.conditions_source is None or source.conditions_retrieved_at is None:
        return (
            "<b>Source of the conditions: entered by hand for this plan.</b> There is no forecast "
            "or observation behind them and no timestamp but the plan's own, so treat every speed "
            "and arrival below as illustrative."
        )
    resolution = (
        f", model resolution {source.conditions_resolution_km:g} km"
        if source.conditions_resolution_km
        else ""
    )
    sampling = (
        "Wind and current were read from that series at the boat's own place and time as the "
        "leg is walked, not held constant for the whole plan."
        if source.conditions_per_leg
        else "The two vectors below are one reading of that series at the start time, not a claim "
        "that the weather is constant."
    )
    return (
        f"<b>Source of the conditions: {_escape(source.conditions_source)} "
        f"({_escape(source.conditions_mode or 'unknown mode')}{resolution}), retrieved "
        f"{format_time(source.conditions_retrieved_at)}{_printed_data_date(source)}.</b> "
        f"{_escape(source.conditions_detail or '')} {sampling}"
    )


def _printed_data_date(source: PlanSource) -> str:
    """The model's data date on the sheet, or the clause that says there is none (SCRUM-1106)."""
    if source.conditions_model_run_at is None:
        return ", and the model gives no data date"
    return f", data date {format_time(source.conditions_model_run_at)}"


def _source_of_conditions(source: PlanSource) -> str:
    """The same fact in one line, for the closing sources block."""
    if source.conditions_source is None or source.conditions_retrieved_at is None:
        return "Conditions: entered by hand for this plan; no source and no observation timestamp."
    sampling = ", sampled at the boat's place and time" if source.conditions_per_leg else ""
    return (
        f"Conditions: {source.conditions_source} ({source.conditions_mode}), retrieved "
        f"{format_time(source.conditions_retrieved_at)}{_printed_data_date(source)}{sampling}; "
        f"{source.conditions_detail or 'no further detail given'}."
    )


def _bullets(lines: Sequence[str], style: ParagraphStyle) -> list[Flowable]:
    """A bullet list that wraps, because a long assumption must not be clipped at the margin."""
    return [Paragraph(_escape(line), style, bulletText="•") for line in lines]


def _cockpit_cell(size: float, *, head: bool = False, bold: bool = False) -> ParagraphStyle:
    """One cockpit style at the adaptive size: black on white, reversed in the header.

    A bold cell gets a bold *style* rather than inline markup: switching fonts inside a paragraph
    splits the run, and a PDF reader then extracts `WP0 2` where the sheet says `WP02`.
    """
    return ParagraphStyle(
        f"cockpit_{'head' if head else 'cell'}_{size}",
        fontName="Helvetica-Bold" if head or bold else "Helvetica",
        fontSize=size,
        leading=size * 1.15,
        textColor=colors.white if head else colors.black,
    )


def _cockpit_size(count: int) -> float:
    """The largest cockpit type the course still fits on one page with."""
    for limit, size in _COCKPIT_SIZES:
        if count <= limit:
            return size
    return _COCKPIT_SMALL


def _cockpit_table_style(size: float) -> TableStyle:
    """Black on white, heavy rules: this page is read in sunlight with gloves on."""
    return TableStyle(
        [
            ("BACKGROUND", (0, 0), (-1, 0), colors.black),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("BACKGROUND", (0, 1), (-1, -1), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.9, colors.black),
            ("BOX", (0, 0), (-1, -1), 2.0, colors.black),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), size * 0.25),
            ("BOTTOMPADDING", (0, 0), (-1, -1), size * 0.25),
        ]
    )


def _plan_table_style() -> TableStyle:
    """The working pages: quiet rules, a shaded header, readable but not shouty."""
    return TableStyle(
        [
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1d3d55")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#9fb3c4")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 2.5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
            ("LEFTPADDING", (0, 0), (-1, -1), 3),
            ("RIGHTPADDING", (0, 0), (-1, -1), 3),
        ]
    )


def _styles() -> dict[str, ParagraphStyle]:
    """Every style the two documents use, built once so a size change stays in one place."""
    styles: dict[str, ParagraphStyle] = {
        "cockpit_brand": ParagraphStyle(
            "cockpit_brand",
            fontName="Helvetica-Bold",
            fontSize=9,
            leading=11,
            textColor=colors.black,
        ),
        "cockpit_title": ParagraphStyle(
            "cockpit_title", fontName="Helvetica-Bold", fontSize=20, leading=23, spaceBefore=1
        ),
        "cockpit_fact": ParagraphStyle(
            "cockpit_fact", fontName="Helvetica", fontSize=9.5, leading=12, spaceBefore=2
        ),
        "cockpit_note": ParagraphStyle(
            "cockpit_note", fontName="Helvetica", fontSize=8.5, leading=11
        ),
        "title": ParagraphStyle(
            "title", fontName="Helvetica-Bold", fontSize=17, leading=20, spaceAfter=2
        ),
        "lede": ParagraphStyle(
            "lede", fontName="Helvetica-Oblique", fontSize=9, leading=12, textColor=colors.grey
        ),
        "heading": ParagraphStyle(
            "heading",
            fontName="Helvetica-Bold",
            fontSize=11,
            leading=14,
            spaceBefore=7,
            spaceAfter=3,
        ),
        "body": ParagraphStyle("body", fontName="Helvetica", fontSize=9, leading=12),
        "note": ParagraphStyle(
            "note", fontName="Helvetica-Oblique", fontSize=8.5, leading=11, spaceBefore=2
        ),
        "warning": ParagraphStyle(
            "warning",
            fontName="Helvetica-Bold",
            fontSize=8.5,
            leading=11,
            textColor=colors.HexColor("#7f2b2b"),
            spaceAfter=1,
        ),
        "head": ParagraphStyle(
            "head", fontName="Helvetica-Bold", fontSize=7.5, leading=9, textColor=colors.white
        ),
        "cell": ParagraphStyle("cell", fontName="Helvetica", fontSize=7.5, leading=9.5),
    }
    return styles


def _zone(name: str) -> tuple[tzinfo, str]:
    """The event's zone, or UTC when this machine has no zone database — and say which it used."""
    try:
        return ZoneInfo(name), name
    except (ZoneInfoNotFoundError, ValueError):
        # A slim image can ship without tzdata. Falling back silently would print the wrong hour
        # under the right label; printing UTC and naming it is the honest failure.
        return UTC, f"UTC; {name} unavailable here"


def _clock(moment: datetime, zone: tzinfo) -> str:
    """A time a person reads off paper: the day, then the clock, in the event's zone."""
    local = moment.astimezone(zone)
    return f"{local.strftime('%a %d %b %H:%M')} {local.strftime('%Z')}".strip()


def _elapsed(seconds: float) -> str:
    """A duration as hours and minutes, the way a finish time is quoted."""
    total = int(round(seconds))
    return f"{total // 3600} h {total % 3600 // 60:02d} min"


def _footer(source: PlanSource, zone_label: str) -> Callable[[Canvas, SimpleDocTemplate], None]:
    """Every page names the plan and when it was written, even loose in the cockpit."""

    def draw(canvas: Canvas, document: SimpleDocTemplate) -> None:
        canvas.saveState()
        canvas.setFont("Helvetica", 7)
        canvas.setFillColor(colors.grey)
        line = (
            f"generated {format_time(source.generated_at)} · {source.boat_name} · "
            f"{source.course_name} · times {zone_label} · page {document.page}"
        )
        canvas.drawString(PAGE_MARGIN, 8 * mm, line)
        canvas.restoreState()

    return draw


def _escape(text: str) -> str:
    """Reportlab's paragraphs read `<` and `&` as markup; a mark name must not become a tag."""
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
