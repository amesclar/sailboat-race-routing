"""The shapes the route check tests: polygons, their holes, and the file that carries them.

A malformed polygon file is a `ConstraintRefusal` — the check cannot run, and saying "clear" would
be a lie — and every refusal names the field at fault. A polygon is closed here, every corner is
`[latitude, longitude]`, and the loader's schema is fixed rather than discovered: the file is
written by an operator.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Literal

from app.constraint_geometry import (
    ConstraintRefusal,
    Position,
    _check_position,
    _point_in_ring,
    _refuse_bad_ring,
)

# The three kinds of polygon the check understands. `restricted` is an area the course documents
# close (a naval range, a swim area); land and shoal are what the boat must stay off.
KINDS: frozenset[str] = frozenset({"land", "shoal", "restricted"})

# What a crossing of each kind is called, so the screen can colour it and a test can assert it.
CROSSING_CODES: dict[str, str] = {
    "land": "crosses_land",
    "shoal": "crosses_shoal",
    "restricted": "enters_restricted_area",
}

Level = Literal["blocking", "warning"]

# What a finding is attached to (SCRUM-1421): a course mark, a plan waypoint or a leg.
AnchorKind = Literal["mark", "waypoint", "leg"]


@dataclass(frozen=True)
class Anchor:
    """The object a finding sits on: its kind and its id.

    A mark's id is its 1-based number in the course, so the screen calls it `Mark 3`; a waypoint's
    id is its own id (`WP04`); a leg's id is its 1-based number in the route.
    """

    kind: AnchorKind
    id: str


@dataclass(frozen=True)
class Obstacle:
    """One closed polygon to stay out of, with the kind that decides how it is reported."""

    name: str
    kind: str
    ring: tuple[Position, ...]
    # Water inside the ring: an island cut out of a depth area, a gap in a hatched restricted area.
    # A position inside one is outside the obstacle (SCRUM-956).
    holes: tuple[tuple[Position, ...], ...] = ()
    # Filled in `__post_init__`: every corner's extent, so a segment nowhere near the polygon is
    # skipped before its edges are looked at. Declared here so it is part of the object.
    bbox: tuple[float, float, float, float] = field(init=False, repr=False)

    def __post_init__(self) -> None:
        """Refuse a polygon that cannot be tested: too few corners, a bad kind, a range error."""
        if not self.name.strip():
            raise ConstraintRefusal("an obstacle needs a name")
        if self.kind not in KINDS:
            raise ConstraintRefusal(
                f"obstacle {self.name!r} has kind {self.kind!r}; it must be one of {sorted(KINDS)}"
            )
        if len(self.ring) < 3:
            raise ConstraintRefusal(
                f"obstacle {self.name!r} needs at least three points to enclose an area, "
                f"not {len(self.ring)}"
            )
        for latitude, longitude in self.ring:
            _check_position(latitude, longitude, where=f"obstacle {self.name!r}")
        _refuse_bad_ring(f"obstacle {self.name!r}", self.ring)
        latitudes = [corner[0] for corner in self.ring]
        longitudes = [corner[1] for corner in self.ring]
        bbox = (min(latitudes), min(longitudes), max(latitudes), max(longitudes))
        object.__setattr__(self, "bbox", bbox)
        for index, hole in enumerate(self.holes, start=1):
            where = f"obstacle {self.name!r} hole {index}"
            if len(hole) < 3:
                raise ConstraintRefusal(
                    f"{where} needs at least three points to enclose an area, not {len(hole)}"
                )
            for latitude, longitude in hole:
                _check_position(latitude, longitude, where=where)
            _refuse_bad_ring(where, hole)
            # The hole's extent has to sit inside the ring's, and its first corner inside the
            # ring itself. Testing every corner would be a corner count times a coastline.
            latitudes = [corner[0] for corner in hole]
            longitudes = [corner[1] for corner in hole]
            inside_extent = (
                min(latitudes) >= bbox[0]
                and min(longitudes) >= bbox[1]
                and max(latitudes) <= bbox[2]
                and max(longitudes) <= bbox[3]
            )
            if not inside_extent or not _point_in_ring(hole[0], self.ring):
                raise ConstraintRefusal(
                    f"{where} reaches outside the obstacle's own ring, so the polygon it cuts is "
                    "not enclosed"
                )


@dataclass(frozen=True)
class ObstacleSet:
    """The polygon file as it was read: where it came from and when, so a caller can say what ran.

    `source` and `retrieved_at` travel to the response because "checked against NOAA ENC 2026-12-05"
    and "checked against a file nobody can name" are different claims, and only one of them is worth
    anything on the water.
    """

    source: str
    retrieved_at: datetime
    obstacles: tuple[Obstacle, ...]


@dataclass(frozen=True)
class CheckedAgainst:
    """What the findings were computed against, named so a reader can weigh them.

    One object rather than a list: the polygon file and the land grid are checked together, and a
    response naming only one of them would overstate what the other is worth.
    """

    source: str
    retrieved_at: datetime


@dataclass(frozen=True)
class RoundMark:
    """A mark and the side the documents say to leave it on, or nothing when they do not say.

    `label` is the mark's number in the course, `WPnn`, when it has one: the sentences the check
    makes name it that way, the same as the schedule, the CSV, the GPX and both PDF tables
    (SCRUM-1031). A mark outside the course has no label, and its own name is used instead.
    """

    name: str
    position: Position
    rounding: str | None = None
    label: str | None = None
    # The mark's 1-based place in the course, so a finding can anchor to `Mark 3` (SCRUM-1421).
    number: int | None = None


@dataclass(frozen=True)
class Finding:
    """One thing the check found, at the place on the chart a person has to look.

    `subject` is the obstacle, mark or line the finding is about, so a screen can group by it
    without parsing the message. `message` is the one sentence a person needs; `evidence` is what
    the check looked at to say it, shown when someone opens the finding up (SCRUM-908).
    """

    level: Level
    code: str
    message: str
    latitude: float
    longitude: float
    subject: str
    evidence: str = ""
    anchor: Anchor = Anchor(kind="leg", id="1")


@dataclass(frozen=True)
class Validation:
    """What the check found, and what it was run against.

    `checked_against` being `None` is the difference between "checked and clean" and "not checked",
    and the warning that travels with it is how the second one says so.
    """

    findings: tuple[Finding, ...]
    checked_against: CheckedAgainst | None
    positions: int

    @property
    def blocking(self) -> tuple[Finding, ...]:
        """The findings that stop the route: a race would protest any one of them."""
        return tuple(finding for finding in self.findings if finding.level == "blocking")

    @property
    def warnings(self) -> tuple[Finding, ...]:
        """The findings that are worth reading and do not stop anything."""
        return tuple(finding for finding in self.findings if finding.level == "warning")

    @property
    def ok(self) -> bool:
        """Whether nothing blocking was found. Says nothing about what was not checked."""
        return not self.blocking


def load_obstacle_set(path: str | Path) -> ObstacleSet:
    """Read the polygon file, refusing a file that cannot be used by naming the field at fault.

    The schema is fixed here rather than discovered, because the file is written by an operator:
    `{"source", "retrieved_at", "obstacles": [{"name", "kind", "ring"}]}`.
    Every ring is closed and every point is `[latitude, longitude]`; anything else is a refusal,
    not a guess.
    """
    file = Path(path)
    try:
        raw = file.read_text(encoding="utf-8")
    except OSError as error:
        raise ConstraintRefusal(f"the obstacle file {file} could not be read: {error}") from error
    try:
        payload: Any = json.loads(raw)
    except json.JSONDecodeError as error:
        raise ConstraintRefusal(f"the obstacle file {file} is not JSON: {error}") from error
    if not isinstance(payload, dict):
        raise ConstraintRefusal(
            "the obstacle file must be a JSON object with source, retrieved_at and obstacles"
        )
    source = _text(payload, "source", where="the obstacle file")
    retrieved_at = _timestamp(payload, "retrieved_at")
    entries = payload.get("obstacles")
    if not isinstance(entries, list) or not entries:
        raise ConstraintRefusal("the obstacle file needs a non-empty obstacles list")
    obstacles: list[Obstacle] = []
    for index, entry in enumerate(entries):
        where = f"obstacles[{index}]"
        if not isinstance(entry, dict):
            raise ConstraintRefusal(f"{where} is not an object")
        name = _text(entry, "name", where=where)
        kind = _text(entry, "kind", where=where)
        ring = entry.get("ring")
        if not isinstance(ring, list):
            raise ConstraintRefusal(f"{where}.ring must be a list of [latitude, longitude] pairs")
        corners = tuple(_position(corner, where=f"{where}.ring") for corner in ring)
        try:
            obstacles.append(Obstacle(name=name, kind=kind, ring=corners))
        except ConstraintRefusal as error:
            raise ConstraintRefusal(f"{where}: {error}") from error
    return ObstacleSet(source=source, retrieved_at=retrieved_at, obstacles=tuple(obstacles))


def _text(payload: dict[str, Any], field: str, *, where: str) -> str:
    """A non-empty string field, refused by name when it is missing or blank."""
    value = payload.get(field)
    if not isinstance(value, str) or not value.strip():
        raise ConstraintRefusal(f"{where}: {field} must be a non-empty string")
    return value.strip()


def _timestamp(payload: dict[str, Any], field: str) -> datetime:
    """An ISO-8601 timestamp that carries a zone: a retrieval time without one is not a time."""
    value = _text(payload, field, where="the obstacle file")
    try:
        moment = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as error:
        raise ConstraintRefusal(
            f"the obstacle file: {field} {value!r} is not an ISO-8601 timestamp"
        ) from error
    if moment.tzinfo is None or moment.utcoffset() is None:
        raise ConstraintRefusal(f"the obstacle file: {field} {value!r} carries no time zone")
    return moment


def _position(value: object, *, where: str) -> Position:
    """One `[latitude, longitude]` pair, refused when it is not two numbers inside the world."""
    if (
        not isinstance(value, list)
        or len(value) != 2
        or not all(isinstance(item, int | float) and not isinstance(item, bool) for item in value)
    ):
        raise ConstraintRefusal(f"{where}: a position must be [latitude, longitude]")
    latitude, longitude = float(value[0]), float(value[1])
    _check_position(latitude, longitude, where=where)
    return latitude, longitude
