"""The plan as a file: GPX 1.1 for the plotter, CSV for the cockpit.

**Where a plan lives: nowhere yet.** `POST /v1/legs/{leg_id}/plans` recomputes the schedule from the
course, the polar and the two vectors and stores nothing, so there is no plan id to export and no
saved copy to open later. The export routes therefore take the *same request body* and render the
same evaluation: one code path, three renderings. Saving a plan, and a URL that opens one, arrives
with the run page (SCRUM-630); when it does, these functions take the stored plan unchanged.

**Waypoint labels live here** so the plan JSON, the GPX and the CSV cannot disagree about which mark
is `WP03`. `app.evaluate` imports `waypoint_labels` from this module for that reason; the import of
the plan type is under `TYPE_CHECKING`, so the two modules do not cycle at run time.

Everything a reader formats goes through `format_time` and `format_number`, for the same reason: a
CSV row whose time differs by a second from the schedule on screen is a bug nobody notices until
the race.
"""

from __future__ import annotations

import csv
import io
import re
from collections.abc import Sequence
from datetime import UTC, datetime
from typing import TYPE_CHECKING
from xml.etree import ElementTree

if TYPE_CHECKING:
    from app.evaluate import Plan, PlannedLeg

GPX_NAMESPACE = "http://www.topografix.com/GPX/1/1"
GPX_CREATOR = "sailboat-race-routing"

# No chartplotter profile is built (SCRUM-608): the owner has not chosen a device and its limits are
# unknown, so the safe side of every plotter is taken until one is. A course longer than this is
# refused with the count rather than truncated, because a plotter that silently lost a mark would be
# worse than one that never received the file. The readable mark names travel in the PDF.
MAX_GPX_WAYPOINTS = 100

# What a plotter can be relied on to hold: ASCII, short. `WP01`..`WP100` already satisfy it; the
# check is here so a future label change cannot break the file quietly.
GPX_NAME = re.compile(r"[A-Za-z0-9_]{1,8}\Z")

CSV_COLUMNS: tuple[str, ...] = (
    "time",
    "waypoint",
    "mark",
    "event",
    "sail",
    "conditions",
    "outside_range",
)

# Registered once, so every element is written in the GPX namespace rather than as `ns0:`.
ElementTree.register_namespace("", GPX_NAMESPACE)

Mark = tuple[str, float, float]
"""A mark as the evaluator receives it: its name and its coordinates."""


def waypoint_labels(names: Sequence[str]) -> list[str]:
    """`WP01..WPn` for the course in order, padded to at least two digits.

    Two digits is what a cockpit sheet wants; a hundred marks get three, because `WP100` must not
    sort between `WP10` and `WP11`.
    """
    width = max(2, len(str(len(names))))
    return [f"WP{position:0{width}d}" for position in range(1, len(names) + 1)]


def format_time(moment: datetime) -> str:
    """One time format, ISO 8601 in UTC with a `Z`, for every file that carries a time.

    Fractional seconds are written when the moment has them rather than dropped: truncating would
    make the CSV disagree with the plan by up to a second, which is exactly the drift nobody
    notices until the gun.
    """
    utc = moment.astimezone(UTC)
    stamp = utc.strftime("%Y-%m-%dT%H:%M:%S")
    return f"{stamp}.{utc.microsecond:06d}Z" if utc.microsecond else f"{stamp}Z"


def format_number(value: float, digits: int = 2) -> str:
    """One number format, so a speed reads the same in the CSV as it does in the plan."""
    return f"{value:.{digits}f}"


def gpx_document(
    plan: Plan,
    marks: Sequence[Mark],
    *,
    boat_name: str,
    course_name: str,
    change_margin: float,
) -> str:
    """Render the plan as GPX 1.1: a waypoint per mark, a track point per arrival.

    The track's description carries the provenance a plotter will not: the boat, the course, the
    sail-change margin the schedule used, and every warning the plan raised. A flagged leg is
    visible here rather than dropped, because the file is what someone sails from.
    """
    labels = waypoint_labels([name for name, _, _ in marks])
    if len(labels) > MAX_GPX_WAYPOINTS:
        raise ValueError(
            f"a GPX export carries at most {MAX_GPX_WAYPOINTS} waypoints and this course has "
            f"{len(labels)}"
        )
    for label in labels:
        if not GPX_NAME.match(label):
            raise ValueError(
                f"the waypoint name {label!r} is not ASCII letters, digits or underscore within "
                "8 characters"
            )
    root = ElementTree.Element(
        f"{{{GPX_NAMESPACE}}}gpx",
        {"version": "1.1", "creator": GPX_CREATOR},
    )

    metadata = ElementTree.SubElement(root, f"{{{GPX_NAMESPACE}}}metadata")
    _text(metadata, "name", f"{boat_name} - {course_name}")
    _text(metadata, "time", format_time(plan.legs[0].started_at))

    for label, (name, latitude, longitude) in zip(labels, marks, strict=True):
        waypoint = ElementTree.SubElement(
            root, f"{{{GPX_NAMESPACE}}}wpt", _coordinates(latitude, longitude)
        )
        _text(waypoint, "name", label)
        _text(waypoint, "desc", name)

    track = ElementTree.SubElement(root, f"{{{GPX_NAMESPACE}}}trk")
    _text(track, "name", f"{boat_name} - {course_name}")
    _text(
        track,
        "desc",
        _track_description(plan, boat_name, course_name, change_margin),
    )
    segment = ElementTree.SubElement(track, f"{{{GPX_NAMESPACE}}}trkseg")
    times = [plan.legs[0].started_at, *(leg.arrived_at for leg in plan.legs)]
    for label, (_, latitude, longitude), moment in zip(labels, marks, times, strict=True):
        point = ElementTree.SubElement(
            segment, f"{{{GPX_NAMESPACE}}}trkpt", _coordinates(latitude, longitude)
        )
        # Schema order is fixed — time before name — and a schema validator does not forgive it.
        _text(point, "time", format_time(moment))
        _text(point, "name", label)

    # A plotter does not care, but a person opening this in a text editor does.
    ElementTree.indent(root, space="  ")
    # `tostring` is typed `Any` for a non-`unicode` encoding; the bytes are what it returns.
    document: bytes = ElementTree.tostring(root, encoding="utf-8", xml_declaration=True)
    return document.decode("utf-8") + "\n"


def csv_document(plan: Plan, marks: Sequence[Mark]) -> str:
    """Render the plan as a schedule: the gun, then one row per arrival.

    The start row carries the sail and conditions in force at the gun and an **empty** flag: a
    start is not measured against the polar, so calling it `false` would claim it had been checked.
    """
    labels = waypoint_labels([name for name, _, _ in marks])
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(CSV_COLUMNS)

    first = plan.legs[0]
    writer.writerow(
        [
            format_time(first.started_at),
            labels[0],
            marks[0][0],
            "start",
            first.sail,
            _conditions(first),
            "",
        ]
    )
    for leg, label, mark in zip(plan.legs, labels[1:], marks[1:], strict=True):
        writer.writerow(
            [
                format_time(leg.arrived_at),
                label,
                mark[0],
                "arrive",
                leg.sail,
                _conditions(leg),
                "true" if leg.outside_range else "false",
            ]
        )
    return buffer.getvalue()


def _conditions(leg: PlannedLeg) -> str:
    """The conditions on one leg, in the words a crew reads on paper."""
    return (
        f"TWA {format_number(leg.twa_deg, 1)} TWS {format_number(leg.tws_knots, 1)} "
        f"BS {format_number(leg.boat_speed_knots)} GS {format_number(leg.ground_speed_knots)}"
    )


def _track_description(plan: Plan, boat_name: str, course_name: str, change_margin: float) -> str:
    """The provenance block: what this track is, how it was planned, and what not to trust."""
    warnings = "; ".join(plan.warnings) if plan.warnings else "none"
    return (
        f"boat: {boat_name}; course: {course_name} ({plan.course_kind}); "
        f"sail-change margin: {format_number(change_margin * 100, 1)}%; "
        f"warnings: {warnings}"
    )


def _coordinates(latitude: float, longitude: float) -> dict[str, str]:
    """The `lat`/`lon` attributes GPX wants, at the precision a few hundred metres needs."""
    return {"lat": f"{latitude:.6f}", "lon": f"{longitude:.6f}"}


def _text(parent: ElementTree.Element, name: str, value: str) -> None:
    """Add one namespaced child element carrying text."""
    ElementTree.SubElement(parent, f"{{{GPX_NAMESPACE}}}{name}").text = value
