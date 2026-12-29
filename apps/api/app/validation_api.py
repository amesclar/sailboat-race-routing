"""`POST /v1/legs/<leg>/validation` and the route's own GPX export.

Two questions a crew asks before a file goes to the plotter, answered separately and in one place:

  - **Is this route legal?** The validation route runs the constraint check over a list of positions
    against the operator's polygon file, the confirmed course's rounding sides and, when given, the
    start and finish lines. Blocking findings and warnings come back apart, each with the position
    on the chart it is about, so the screen can put a marker where the problem is instead of a
    sentence in a box.
  - **What does the route look like as a file?** `/legs/<leg>/routes/gpx` renders the route, not the
    course: the plan's own `/plans/gpx` stays the official course the SI published.

**Both refuse an unconfirmed course with 409**, the same way planning and exporting do. A route
that has not been checked against a course nobody confirmed is a guess with a chart position on it.

**The check never claims more than it did.** Every route is checked against the GLOBE 1 km land grid
that ships with the image, so `checked_against` names it; with `CONSTRAINTS_PATH` set it names the
operator's polygon file too. With neither — no file and a grid that could not be read — the response
carries a warning saying land was not checked and `checked_against: null`. `ok` means nothing
blocking was found, and the warning is how a reader tells that from "the water is clear".
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from fastapi import APIRouter, HTTPException, Response, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app import chart_data, depth_mask, land_mask
from app.config import get_settings
from app.constraints import (
    AnchorKind,
    ConstraintRefusal,
    Finding,
    Line,
    ObstacleSet,
    Position,
    RoundMark,
    check,
    load_obstacle_set,
)
from app.dependencies import SessionDep, course_for_leg, leg_or_404
from app.exports import route_gpx_document, waypoint_labels
from app.gaps import DepthCoverage
from app.gpxcheck import check_gpx
from app.land_mask import LandGrid
from app.models import Course
from app.plan_schemas import WaypointOut
from app.plan_waypoints import Waypoint

router = APIRouter(prefix="/v1", tags=["validation"])


class PositionIn(BaseModel):
    """One chart position: latitude first, the order every other body uses."""

    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)


class LineIn(BaseModel):
    """A start or finish line, as the two ends a person can see on the chart."""

    ends: list[PositionIn] = Field(min_length=2, max_length=2)


class ValidationIn(BaseModel):
    """A route to check: the course it is sailed on, its points, and the lines it must cross.

    `waypoints` carries the plan's waypoints with their ids and kinds (SCRUM-1420); the check
    anchors any waypoint-level finding to its id (SCRUM-1421).
    """

    course_id: int
    positions: list[PositionIn] = Field(min_length=2)
    start_line: LineIn | None = None
    finish_line: LineIn | None = None
    waypoints: list[WaypointOut] = Field(default_factory=list)


class RouteGpxIn(BaseModel):
    """A route to write as a file: its points, and what to call it."""

    course_id: int
    positions: list[PositionIn] = Field(min_length=2)
    name: str = Field(default="Optimised route", min_length=1, max_length=120)


class AnchorOut(BaseModel):
    """The object a finding sits on (SCRUM-1421): `mark`, `waypoint` or `leg`, with its id."""

    kind: AnchorKind
    id: str


class FindingOut(BaseModel):
    """One finding, with the position the screen marks and the thing it is about.

    `waypoint` is the route point nearest the finding, named with the mark frame (`M03`), so a
    reader can tell which mark a row is about when several marks crowd the same shore (SCRUM-908).
    `anchor` is the object the finding belongs to (SCRUM-1421): a mark by its course number, a
    waypoint by its id, or a leg by its number, so the row can name it (`Mark 3`, `WP04`, `Leg 2`).
    `evidence` is what the check looked at, kept out of `message` so the row stays one sentence.
    """

    level: Literal["blocking", "warning"]
    code: str
    message: str
    latitude: float
    longitude: float
    subject: str
    waypoint: str
    evidence: str
    anchor: AnchorOut


class CheckedAgainstOut(BaseModel):
    """What the check ran against — grid, polygon file or both — and when it was taken."""

    source: str
    retrieved_at: datetime


class ValidationOut(BaseModel):
    """Everything the check found, and what it was run against.

    `checked_against: null` means no polygon file was configured: `blocking` is then only about the
    course and the lines, and `warnings` says so in words.
    """

    course_id: int
    ok: bool
    positions: int
    blocking: list[FindingOut]
    warnings: list[FindingOut]
    checked_against: CheckedAgainstOut | None


def _nearest_waypoint(finding: Finding, positions: list[Position], labels: list[str]) -> str:
    """The route point nearest the finding, as its frame: the mark the crew should look at.

    A crossing sits on a leg, so "nearest point" can be either end of the leg; that is the point of
    naming it at all — it narrows five rows to one mark instead of five identical sentences.
    """
    index = min(
        range(len(positions)),
        key=lambda at: (
            (positions[at][0] - finding.latitude) ** 2 + (positions[at][1] - finding.longitude) ** 2
        ),
    )
    return labels[index]


def _finding_out(finding: Finding, positions: list[Position], labels: list[str]) -> FindingOut:
    """One finding as the API returns it, with the waypoint it belongs to."""
    return FindingOut(
        level=finding.level,
        code=finding.code,
        message=finding.message,
        latitude=finding.latitude,
        longitude=finding.longitude,
        subject=finding.subject,
        waypoint=_nearest_waypoint(finding, positions, labels),
        evidence=finding.evidence,
        anchor=AnchorOut(kind=finding.anchor.kind, id=finding.anchor.id),
    )


def _verified_course(session: Session, leg_id: int, course_id: int) -> Course:
    """The course, refused 404 when it is unknown and 409 when the crew has not confirmed it."""
    leg = leg_or_404(session, leg_id)
    course = course_for_leg(session, course_id, leg)
    if course.kind != "verified":
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"course {course.id} is {course.kind}, not confirmed; place its marks on the map and "
            "confirm it before checking a route against it",
        )
    return course


def _obstacles() -> ObstacleSet | None:
    """The chart extracts and the operator's polygon file together, or `None` when neither is set.

    The recorded extracts are the chart data the check reads without anyone configuring it
    (SCRUM-658); the operator's file stays as an addition, not a replacement. Either one that is
    configured but unusable is a fault in the deployment, so it is a 503 naming the field at fault
    rather than a 500 with a traceback: nobody at the chart table can fix either, but only one of
    them says what to fix.
    """
    settings = get_settings()
    try:
        chart = chart_data.load(settings.chart_directory)
    except ConstraintRefusal as error:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            f"the chart data cannot be used: {error}",
        ) from error
    if settings.constraints_path is None:
        return chart
    try:
        operator = load_obstacle_set(settings.constraints_path)
    except ConstraintRefusal as error:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            f"the obstacle file cannot be used: {error}",
        ) from error
    return chart_data.combine((chart, operator))


def _land_mask() -> LandGrid | None:
    """The land grid this process reads, or `None` when it cannot be used.

    A grid that cannot be read is not a 503 the way an unusable polygon file is: the check still
    answers about the course, the lines and the operator's polygons, and says in a warning that land
    was not looked at. The grid ships with the image, so a missing one is a fault in the build,
    which `/health` names rather than a route refusing every plan.
    """
    return land_mask.load(get_settings().land_mask_file)


def _depth() -> DepthCoverage | None:
    """The depth recording the router reads, or `None` when it cannot be used.

    The pre-flight walks the course against it (SCRUM-944), so a leg over water the recording does
    not cover is named. No draft is applied here: this asks only whether there is data, not whether
    the boat fits, which is the plan's own warning.
    """
    settings = get_settings()
    return depth_mask.read_all(settings.depth_mask_file, settings.depth_overlay_dir)


def _marks(course: Course) -> tuple[RoundMark, ...]:
    """The confirmed course's marks, in order, with the side the documents gave and its number.

    Each mark carries its `Mnn` label (SCRUM-1031, SCRUM-1462), so the sentences the check makes
    name a mark the way the schedule, the CSV, the GPX and both PDF tables name it.
    """
    labels = waypoint_labels([mark.name for mark in course.marks])
    return tuple(
        RoundMark(
            name=mark.name,
            position=(mark.latitude, mark.longitude),
            rounding=mark.rounding,
            label=label,
            number=number,
        )
        for number, (mark, label) in enumerate(zip(course.marks, labels, strict=True), start=1)
    )


def _line(line: LineIn | None) -> Line | None:
    """One requested line as the check takes it, or `None` when the race has no such line."""
    if line is None:
        return None
    first, second = line.ends
    return Line(ends=((first.latitude, first.longitude), (second.latitude, second.longitude)))


def _positions(positions: list[PositionIn]) -> list[Position]:
    """The requested route as position tuples, in order."""
    return [(position.latitude, position.longitude) for position in positions]


@router.post("/legs/{leg_id}/validation", response_model=ValidationOut)
def validate_route(leg_id: int, payload: ValidationIn, session: SessionDep) -> ValidationOut:
    """Check a route against the polygons, the marks' rounding sides and the lines.

    Nothing is stored: the check is a pure function of the course, the polygons and the route, so
    the same inputs give the same findings, and a saved verdict could only go stale.
    """
    course = _verified_course(session, leg_id, payload.course_id)
    obstacles = _obstacles()
    positions = _positions(payload.positions)
    labels = waypoint_labels([str(at) for at in range(len(positions))])
    try:
        validation = check(
            positions,
            obstacles=obstacles,
            mask=_land_mask(),
            depth=_depth(),
            marks=_marks(course),
            start_line=_line(payload.start_line),
            finish_line=_line(payload.finish_line),
            waypoints=tuple(
                Waypoint(
                    id=waypoint.id,
                    latitude=waypoint.latitude,
                    longitude=waypoint.longitude,
                    kind=waypoint.kind,
                    order=waypoint.order,
                    user_moved=waypoint.user_moved,
                )
                for waypoint in payload.waypoints
            ),
        )
    except ConstraintRefusal as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)) from error
    return ValidationOut(
        course_id=course.id,
        ok=validation.ok,
        positions=validation.positions,
        blocking=[_finding_out(finding, positions, labels) for finding in validation.blocking],
        warnings=[_finding_out(finding, positions, labels) for finding in validation.warnings],
        checked_against=(
            None
            if validation.checked_against is None
            else CheckedAgainstOut(
                source=validation.checked_against.source,
                retrieved_at=validation.checked_against.retrieved_at,
            )
        ),
    )


@router.post("/legs/{leg_id}/routes/gpx", response_class=Response)
def export_route_gpx(leg_id: int, payload: RouteGpxIn, session: SessionDep) -> Response:
    """The route the planner chose, as GPX 1.1 — the counterpart of the plan's official-course file.

    The document is validated against the vendored schema before it is returned, so the file a
    plotter receives is one that passed the same check the tests make.
    """
    course = _verified_course(session, leg_id, payload.course_id)
    marks = [(mark.name, mark.latitude, mark.longitude) for mark in course.marks]
    try:
        document = route_gpx_document(
            _positions(payload.positions),
            name=payload.name,
            course_name=course.leg.event.name,
            marks=marks,
            note="the route the planner chose, not the course the SI published",
        )
        check_gpx(document)
    except ValueError as error:
        # Both the renderer and the schema gate raise `ValueError`, so one handler keeps the
        # refusal shape the other export routes use.
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)) from error
    return Response(
        content=document,
        media_type="application/gpx+xml",
        headers={"content-disposition": f'attachment; filename="route-leg-{leg_id}.gpx"'},
    )
