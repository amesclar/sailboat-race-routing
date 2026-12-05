"""The SI/NOR import contract: the pasted object, its checks, and the draft course they produce.

The contract is documented in `docs/si-nor-intake.md`. This module is the fail-closed half: it
parses the object strictly (an unknown key or version is refused, never ignored), checks every
coordinate it can, and turns one chosen course into the marks the crew will confirm on the map.

The documents routinely print no coordinates at all — the committed Southern Sound SI is one of
them — so an unpositioned mark is reported as unplaced rather than guessed. Import creates the
published course; confirmation is what turns it into a course a plan may use.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from math import asin, cos, radians, sin, sqrt
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

SCHEMA_VERSION = "1.0"

# Two degrees is roughly 120 nm: wide enough for a venue and its approaches, narrow enough that a
# swapped pair, a dropped minus sign or the wrong ocean fails instead of importing a course in the
# Atlantic. The check is against the start line, so it needs no venue table.
VENUE_WINDOW_DEG = 2.0
_EARTH_RADIUS_NM = 3440.065


class IntakeRefusal(ValueError):
    """A document refused with the JSON field that caused it."""

    def __init__(self, field: str, message: str) -> None:
        super().__init__(f"{field}: {message}")
        self.field = field


class _Strict(BaseModel):
    """Every object in the contract refuses a key it does not know, rather than dropping it."""

    model_config = ConfigDict(extra="forbid")


class IntakeEnd(_Strict):
    """One end of the start or finish line."""

    name: str = Field(min_length=1, max_length=120)
    lat: float | None = Field(default=None, ge=-90, le=90)
    lon: float | None = Field(default=None, ge=-180, le=180)
    coordinate_as_written: str = Field(default="", max_length=120)


class IntakeLine(_Strict):
    """A start or finish line: what it is, its ends, and the words that said so."""

    description: str = Field(default="", max_length=480)
    ends: list[IntakeEnd] = Field(default_factory=list)
    source: str = Field(default="", max_length=240)


class IntakeLeg(_Strict):
    """One mark in a course, with the quoting rule the document used for it."""

    order: int = Field(ge=1)
    mark: str = Field(min_length=1, max_length=120)
    lat: float | None = Field(default=None, ge=-90, le=90)
    lon: float | None = Field(default=None, ge=-180, le=180)
    coordinate_as_written: str = Field(default="", max_length=120)
    rounding: Literal["port", "starboard", "none"] | None = None
    source: str = Field(default="", max_length=480)


class IntakeCourse(_Strict):
    """One course: fixed or chosen by signal, and the marks in the order they are rounded."""

    id: str = Field(min_length=1, max_length=80)
    description: str = Field(default="", max_length=480)
    selected_by: Literal["fixed", "signal", "other"] = "fixed"
    legs: list[IntakeLeg] = Field(default_factory=list)


class IntakeEvent(_Strict):
    """What and when the race is."""

    name: str = Field(min_length=1, max_length=160)
    organizer: str = Field(default="", max_length=160)
    venue: str = Field(default="", max_length=160)
    dates: list[date] = Field(default_factory=list)
    time_zone: str = Field(default="", max_length=64)


class IntakeDivision(_Strict):
    """One start: its class, its rating system and the course it sails."""

    name: str = Field(min_length=1, max_length=120)
    rating_system: Literal["ORC", "PHRF", "OneDesign", "Other"]
    start_time_local: str = Field(default="", max_length=5)
    course_id: str = Field(default="", max_length=80)


class IntakeRestrictedArea(_Strict):
    """An area the fleet must avoid; a polygon only when the document draws one."""

    name: str = Field(min_length=1, max_length=160)
    type: Literal["prohibited", "caution", "traffic_separation", "other"]
    polygon: list[tuple[float, float]] = Field(default_factory=list)
    description: str = Field(default="", max_length=480)
    source: str = Field(default="", max_length=240)


class IntakeTimeLimits(_Strict):
    """The finish deadline and anything else that does not fit it, quoted."""

    finish_deadline_local: str | None = Field(default=None, max_length=5)
    other: str = Field(default="", max_length=480)
    source: str = Field(default="", max_length=240)


class IntakeRule(_Strict):
    """One routing rule, quoted rather than paraphrased."""

    rule: str = Field(min_length=1, max_length=480)
    source: str = Field(default="", max_length=240)


class IntakeConflict(_Strict):
    """A place where the NOR and SI disagree, and which one wins."""

    topic: str = Field(min_length=1, max_length=240)
    detail: str = Field(min_length=1, max_length=480)
    source: str = Field(default="", max_length=240)


class SiNorDocument(_Strict):
    """The object a chat returns from a NOR and an SI, exactly as documented."""

    schema_version: Literal["1.0"]
    event: IntakeEvent
    divisions: list[IntakeDivision] = Field(default_factory=list)
    start_line: IntakeLine
    courses: list[IntakeCourse] = Field(default_factory=list)
    finish_line: IntakeLine
    restricted_areas: list[IntakeRestrictedArea] = Field(default_factory=list)
    time_limits: IntakeTimeLimits
    routing_rules: list[IntakeRule] = Field(default_factory=list)
    conflicts: list[IntakeConflict] = Field(default_factory=list)
    unanswered: list[int] = Field(default_factory=list)


class SiNorImport(_Strict):
    """An import request: the document, and which of its courses the crew is sailing."""

    document: SiNorDocument
    course_id: str | None = Field(default=None, max_length=80)


@dataclass(frozen=True)
class IntakeMark:
    """A positioned mark, with the quote that justifies it."""

    name: str
    latitude: float
    longitude: float
    rounding: str | None
    position: int
    source_quote: str


@dataclass(frozen=True)
class IntakeDraft:
    """What an import produces: the chosen course, its placed marks and what it could not place."""

    course: IntakeCourse
    marks: list[IntakeMark]
    unplaced: list[str]
    checks: list[str]


def _nm_between(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance in nautical miles; a sphere is plenty for a venue check."""
    phi1, phi2 = radians(lat1), radians(lat2)
    d_lat = phi2 - phi1
    d_lon = radians(lon2 - lon1)
    haversine = sin(d_lat / 2) ** 2 + cos(phi1) * cos(phi2) * sin(d_lon / 2) ** 2
    return 2 * _EARTH_RADIUS_NM * asin(min(1.0, sqrt(haversine)))


def _reference(document: SiNorDocument) -> tuple[float, float] | None:
    """The first printed point, used as the centre of the venue window; None if none is printed."""
    points: list[tuple[float, float]] = [
        (end.lat, end.lon)
        for end in [*document.start_line.ends, *document.finish_line.ends]
        if end.lat is not None and end.lon is not None
    ]
    for course in document.courses:
        points += [
            (leg.lat, leg.lon) for leg in course.legs if leg.lat is not None and leg.lon is not None
        ]
    return points[0] if points else None


def _choose(document: SiNorDocument, course_id: str | None) -> tuple[int, IntakeCourse]:
    """The course the crew named, or the only one; a name the document lacks is refused."""
    if not document.courses:
        raise IntakeRefusal("courses", "the document contains no course to import")
    if course_id is None:
        return 0, document.courses[0]
    for index, course in enumerate(document.courses):
        if course.id == course_id:
            return index, course
    named = ", ".join(course.id for course in document.courses)
    raise IntakeRefusal(
        "course_id", f"course '{course_id}' is not in the document; it names {named}"
    )


def _check_divisions(document: SiNorDocument) -> None:
    """A division may only name a course the same document carries."""
    ids = {course.id for course in document.courses}
    for index, division in enumerate(document.divisions):
        if division.course_id and division.course_id not in ids:
            raise IntakeRefusal(
                f"divisions[{index}].course_id",
                f"division '{division.name}' sails course '{division.course_id}', "
                "which the document does not describe",
            )


def draft(document: SiNorDocument, course_id: str | None = None) -> IntakeDraft:
    """Check one course and turn it into positioned marks, unplaced names and the notes to show."""
    _check_divisions(document)
    index, course = _choose(document, course_id)
    if course.selected_by == "signal" and not course.legs:
        raise IntakeRefusal(
            f"courses[{index}].legs",
            "the course is chosen by signal and names no marks; there is nothing to confirm",
        )
    reference = _reference(document)
    # The document's own numbering is trusted for order; positions are renumbered from zero.
    ordered = sorted(course.legs, key=lambda leg: leg.order)

    seen: set[str] = set()
    marks: list[IntakeMark] = []
    unplaced: list[str] = []
    checks: list[str] = []
    for position, leg in enumerate(ordered):
        name = leg.mark.strip()
        key = name.casefold()
        if key in seen:
            raise IntakeRefusal(
                f"courses[{index}].legs[{position}].mark",
                f"mark '{name}' appears more than once; the order would be ambiguous",
            )
        seen.add(key)
        if leg.lat is None or leg.lon is None:
            unplaced.append(name)
            continue
        if reference is not None:
            away = _nm_between(reference[0], reference[1], leg.lat, leg.lon)
            if away > VENUE_WINDOW_DEG * 60:
                raise IntakeRefusal(
                    f"courses[{index}].legs[{position}].lat",
                    f"mark '{name}' is {away:.0f} nm from the start line; a swapped, unsigned or "
                    "wrong-hemisphere coordinate lands here",
                )
        marks.append(
            IntakeMark(
                name=name,
                latitude=leg.lat,
                longitude=leg.lon,
                rounding=leg.rounding,
                position=position,
                source_quote=leg.source,
            )
        )

    if unplaced:
        checks.append(
            f"{len(unplaced)} mark(s) have no printed position and must be placed on the chart: "
            + ", ".join(unplaced)
        )
    if reference is None:
        checks.append(
            "the documents print no coordinates, so the venue check could not run; every position "
            "came from the crew"
        )
    if course.selected_by == "signal":
        checks.append("the course is chosen by signal; confirm the marks on the day")
    return IntakeDraft(course=course, marks=marks, unplaced=unplaced, checks=checks)
