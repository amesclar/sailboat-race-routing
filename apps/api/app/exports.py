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

**Two GPX files, two meanings** (SCRUM-605). `gpx_document` is the official course: waypoints on the
marks in order, plus the track the schedule was walked along. `route_gpx_document` is the route the
planner chose: a track through the solved points, with the marks still shown and named where the
route passes them. A plotter shows both, and the file a person loads has to be the one they meant.
"""

from __future__ import annotations

import csv
import io
import math
import re
from collections.abc import Sequence
from datetime import UTC, datetime
from typing import TYPE_CHECKING
from xml.etree import ElementTree

from app.boat_tuning import DEFAULT_TUNING, Tuning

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

RoutePoint = tuple[float, float]
"""One point of a route: its latitude and longitude, in the order every other module uses."""

# A route point this close to a course mark is that mark, so the plotter shows `WP03` where the
# route rounds the third mark rather than an anonymous triangle beside it.
MARK_MATCH_NM = 0.02

# A plotted route can be dense; this is far past what a coastal race needs and keeps a mistaken
# track log from becoming a file no device will open.
MAX_ROUTE_POINTS = 2_000

# What both files say about themselves (SCRUM-823). The page carries the longer sentence
# (`apps/web/src/navigationNotice.ts`); a plotter shows one line of description, so the file
# says the same three things in fewer words. `docs/navigation-notice.md` records both wordings.
NOT_A_NAVIGATION_INSTRUCTION = (
    "not for navigation: a suggested route over public chart and forecast services; "
    "check current charts and notices to mariners before you use it"
)


# About a metre of longitude per nautical mile of northing: enough to match a route point to a mark.
NM_PER_DEGREE = 60.0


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


def polar_source_text(source: str | None) -> str:
    """Where a polar's numbers come from, or the words for nobody saying so (SCRUM-1040).

    A table may arrive with the line left empty, and an empty cell would read as a blank. The
    sheet and the CSV say in words that no source was given.
    """
    return (source or "").strip() or "source not given"


def polar_line(name: str, source: str | None, confidence: str) -> str:
    """One sentence naming the table behind a plan, for the CSV's last line (SCRUM-1040)."""
    return f"polar: {name}, source: {polar_source_text(source)} (confidence: {confidence})"


def gpx_document(
    plan: Plan,
    marks: Sequence[Mark],
    *,
    boat_name: str,
    course_name: str,
    change_margin: float,
    tuning: Tuning | None = None,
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
        _track_description(plan, boat_name, course_name, change_margin, tuning or DEFAULT_TUNING),
    )
    segment = ElementTree.SubElement(track, f"{{{GPX_NAMESPACE}}}trkseg")
    if plan.legs[0].points:
        # A routed plan carries the line the planner chose, point by point with its own moment,
        # and the mark it reaches at the end of each leg keeps its `WP` label. A fixed track has
        # no points, so its legs are walked mark to mark below.
        for leg, label in zip(plan.legs, labels[1:], strict=True):
            for last, track_point in enumerate(leg.points):
                point = ElementTree.SubElement(
                    segment,
                    f"{{{GPX_NAMESPACE}}}trkpt",
                    _coordinates(track_point.latitude, track_point.longitude),
                )
                _text(point, "time", format_time(track_point.arrived_at))
                if last == len(leg.points) - 1:
                    _text(point, "name", label)
    else:
        times = [plan.legs[0].started_at, *(leg.arrived_at for leg in plan.legs)]
        for label, (_, latitude, longitude), moment in zip(labels, marks, times, strict=True):
            point = ElementTree.SubElement(
                segment, f"{{{GPX_NAMESPACE}}}trkpt", _coordinates(latitude, longitude)
            )
            # Schema order is fixed — time before name — and a schema validator does not
            # forgive it.
            _text(point, "time", format_time(moment))
            _text(point, "name", label)

    # A plotter does not care, but a person opening this in a text editor does.
    ElementTree.indent(root, space="  ")
    # `tostring` is typed `Any` for a non-`unicode` encoding; the bytes are what it returns.
    document: bytes = ElementTree.tostring(root, encoding="utf-8", xml_declaration=True)
    return document.decode("utf-8") + "\n"


def _local_nm(first: RoutePoint, second: RoutePoint) -> float:
    """Distance in nautical miles on a local plane, for matching a route point to a mark.

    The same order of accuracy the constraint check uses, and for the same reason: this decides
    whether a point within a couple of hundredths of a mile *is* the mark, which no projection
    argument can change.
    """
    reference = (first[0] + second[0]) / 2
    east = (second[1] - first[1]) * NM_PER_DEGREE * math.cos(math.radians(reference))
    north = (second[0] - first[0]) * NM_PER_DEGREE
    return math.hypot(east, north)


def route_gpx_document(
    positions: Sequence[RoutePoint],
    *,
    name: str,
    course_name: str,
    marks: Sequence[Mark] = (),
    note: str | None = None,
) -> str:
    """The optimised route as GPX 1.1: one track through the points that were solved for.

    This is deliberately **not** the plan's file. `gpx_document` writes the course the SI published
    as `WP01..WPn` waypoints along the marks, which is the official route; this writes the line the
    planner chose, and names a track point `WP03` only where the route actually passes the third
    mark. Two files that look alike but mean different things is exactly the confusion the two
    routes exist to prevent, so each says in its track description which one it is.

    The route carries no times: a supplied route is a line, not a schedule, and inventing a clock
    here would make the file disagree with whatever produced the route. The plan's export has the
    schedule.
    """
    if len(positions) < 2:
        raise ValueError("a route needs at least two positions to be a track")
    if len(positions) > MAX_ROUTE_POINTS:
        raise ValueError(
            f"a GPX route carries at most {MAX_ROUTE_POINTS} points and this one has "
            f"{len(positions)}"
        )
    labels = waypoint_labels([mark[0] for mark in marks])
    root = ElementTree.Element(
        f"{{{GPX_NAMESPACE}}}gpx",
        {"version": "1.1", "creator": GPX_CREATOR},
    )
    metadata = ElementTree.SubElement(root, f"{{{GPX_NAMESPACE}}}metadata")
    _text(metadata, "name", f"{name} - {course_name}")

    # The marks are still the course, so they stay visible beside the route rather than only in the
    # points where the route happens to pass them.
    for label, (mark_name, latitude, longitude) in zip(labels, marks, strict=True):
        waypoint = ElementTree.SubElement(
            root, f"{{{GPX_NAMESPACE}}}wpt", _coordinates(latitude, longitude)
        )
        _text(waypoint, "name", label)
        _text(waypoint, "desc", mark_name)

    track = ElementTree.SubElement(root, f"{{{GPX_NAMESPACE}}}trk")
    _text(track, "name", f"{name} - {course_name}")
    description = (
        f"route: {name}; course: {course_name}; points: {len(positions)}; "
        f"{NOT_A_NAVIGATION_INSTRUCTION}"
    )
    _text(track, "desc", f"{description}; {note}" if note else description)
    segment = ElementTree.SubElement(track, f"{{{GPX_NAMESPACE}}}trkseg")
    for index, (latitude, longitude) in enumerate(positions, start=1):
        point = ElementTree.SubElement(
            segment, f"{{{GPX_NAMESPACE}}}trkpt", _coordinates(latitude, longitude)
        )
        match = next(
            (
                label
                for label, mark in zip(labels, marks, strict=True)
                if _local_nm((latitude, longitude), (mark[1], mark[2])) <= MARK_MATCH_NM
            ),
            None,
        )
        if match is not None:
            _text(point, "name", match)
        else:
            _text(point, "desc", f"route point {index}")

    ElementTree.indent(root, space="  ")
    document: bytes = ElementTree.tostring(root, encoding="utf-8", xml_declaration=True)
    return document.decode("utf-8") + "\n"


def tuning_line(tuning: Tuning | None = None) -> str:
    """The effective tuning values in one sentence, in the words the screen uses (SCRUM-1206)."""
    values = tuning or DEFAULT_TUNING
    return (
        f"boat and sail age adjustment {format_number(values.adjustment_factor, 2)}; "
        f"crew sail-change time {values.sail_change_penalty_seconds} s; "
        f"tack/gybe time {values.tack_gybe_penalty_seconds} s"
    )


def csv_document(
    plan: Plan,
    marks: Sequence[Mark],
    *,
    polar: str | None = None,
    tuning: Tuning | None = None,
) -> str:
    """Render the plan as a schedule: the gun, then one row per arrival.

    The start row carries the sail and conditions in force at the gun and an **empty** flag: a
    start is not measured against the polar, so calling it `false` would claim it had been checked.

    `polar`, when given, is written as a final `#` line: the crew reads which table the numbers
    came from, and a reader that stops at the last data row is not shifted by it (SCRUM-1040).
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
    # The tuning values the schedule was priced with (SCRUM-1206), then (when given) the polar
    # table: the polar line stays the last line, so a reader that stops at the end is not shifted.
    buffer.write(f"# tuning: {tuning_line(tuning)}\n")
    if polar:
        buffer.write(f"# {polar}\n")
    return buffer.getvalue()


def _conditions(leg: PlannedLeg) -> str:
    """The conditions on one leg, in the words a crew reads on paper."""
    return (
        f"TWA {format_number(leg.twa_deg, 1)} TWS {format_number(leg.tws_knots, 1)} "
        f"BS {format_number(leg.boat_speed_knots)} GS {format_number(leg.ground_speed_knots)}"
    )


def _track_description(
    plan: Plan,
    boat_name: str,
    course_name: str,
    change_margin: float,
    tuning: Tuning,
) -> str:
    """The provenance block: what this track is, how it was planned, and what not to trust."""
    warnings = "; ".join(plan.warnings) if plan.warnings else "none"
    # The track is the one thing a reader must not have to guess: a routed plan's line is the
    # one the planner found, and a fixed track's legs are chords between the marks.
    track = "the line the planner found" if plan.legs[0].points else "the marks joined straight"
    return (
        f"boat: {boat_name}; course: {course_name} ({plan.course_kind}); track: {track}; "
        f"sail-change margin: {format_number(change_margin * 100, 1)}%; "
        f"{tuning_line(tuning)}; "
        f"warnings: {warnings}; {NOT_A_NAVIGATION_INSTRUCTION}"
    )


def _coordinates(latitude: float, longitude: float) -> dict[str, str]:
    """The `lat`/`lon` attributes GPX wants, at the precision a few hundred metres needs."""
    return {"lat": f"{latitude:.6f}", "lon": f"{longitude:.6f}"}


def _text(parent: ElementTree.Element, name: str, value: str) -> None:
    """Add one namespaced child element carrying text."""
    ElementTree.SubElement(parent, f"{{{GPX_NAMESPACE}}}{name}").text = value
