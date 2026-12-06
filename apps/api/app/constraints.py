"""Route constraints: land, restricted water, rounding sides and the start and finish lines.

What this module can and cannot say is the whole point of it. It answers four questions about a
list of positions — does a segment cross a polygon, was a mark left on the side the SI names, did
the route cross the start line the right way and the finish line the right way — and nothing else.
It never decides that water is clear: with no polygon file configured it says so as a warning and
reports no obstacle finding at all, because a silent pass would be a claim nobody made.

**Where the shapes come from.** Two sources, checked together and named separately in the answer.
An operator supplies one JSON file of polygons (`CONSTRAINTS_PATH`); without it, shoals and
restricted areas are not checked and the response says so. Beside that, `app/land_mask.py` reads the
GLOBE 1 km land grid that ships with the image, so land is checked on every route even before the
OSM seamark and NOAA ENC adapters (SCRUM-658) exist — coarsely: one cell is about a kilometre, and a
cell that touches the shore counts as land. The committed polygon fixture is a synthetic square,
labelled as such; the grid is a real, coarse dataset and every finding it makes says which grid it
came from.

A mask hit is a *transit*, not a touch: the route has to enter land and come back out of it inside
one segment. A route that begins or ends in a cell the grid calls land is left to the operator's
polygons, because a finish mark on the shoreline sits inside a coastal cell and refusing it for
being "on the beach" would teach a crew to ignore the check.

**Geometry is planar and local.** Points are projected to nautical miles east and north of one
reference latitude (`_plane`), which is exact enough over a leg or two of a coastal race and wrong
over a degree of latitude: a metre of error per mile of northing is the scale to expect. A real
projection, a spatial index and polygon edge cases (antimeridian, holes, self-intersection) belong
with the chart adapters, not here.

**Refusals vs findings.** A malformed polygon file or a route with fewer than two points is a
`ConstraintRefusal` — the check cannot run, and saying "clear" would be a lie. A route that crosses
land, rounds a mark the wrong way or misses a line is a *finding*: blocking for a rule the race
would protest, warning for something nobody could check.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Literal

from app.land_mask import LandGrid

# The three kinds of polygon the check understands. `restricted` is an area the course documents
# close (a naval range, a swim area); land and shoal are what the boat must stay off.
KINDS: frozenset[str] = frozenset({"land", "shoal", "restricted"})

# What a crossing of each kind is called, so the screen can colour it and a test can assert it.
CROSSING_CODES: dict[str, str] = {
    "land": "crosses_land",
    "shoal": "crosses_shoal",
    "restricted": "enters_restricted_area",
}

# How close a route has to come to a mark to have rounded it: about 90 m. A mark is a buoy, and a
# route that passes a hundred metres away in open water has not rounded it.
ROUNDING_RADIUS_NM = 0.05

# How far apart the land grid is sampled along a leg: about 185 m, five samples to a 1 km cell, so a
# leg cannot step over a cell of land between two samples. A constant rather than a setting because
# it belongs to the grid, not to the deployment: a finer chart arrives with its own module.
LAND_SAMPLE_NM = 0.1

# How many consecutive land samples make a crossing: two, about 370 m. One sample is a corner clip,
# which is the grid's resolution rather than the boat's course.
LAND_MIN_SAMPLES = 2

# One nautical mile per minute of latitude, which is what makes the plane exact in the northing.
NM_PER_DEGREE = 60.0

Position = tuple[float, float]
Level = Literal["blocking", "warning"]


class ConstraintRefusal(ValueError):
    """A polygon file or a route the check cannot use, refused by naming what is wrong.

    A refusal is not a finding: the check did not run, and nothing here may be read as "clear".
    """


@dataclass(frozen=True)
class Obstacle:
    """One closed polygon to stay out of, with the kind that decides how it is reported."""

    name: str
    kind: str
    ring: tuple[Position, ...]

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
    """A mark and the side the documents say to leave it on, or nothing when they do not say."""

    name: str
    position: Position
    rounding: str | None = None


@dataclass(frozen=True)
class Line:
    """A start or finish line: the two ends the SI stakes it between."""

    ends: tuple[Position, Position]


@dataclass(frozen=True)
class Finding:
    """One thing the check found, at the place on the chart a person has to look.

    `subject` is the obstacle, mark or line the finding is about, so a screen can group by it
    without parsing the message.
    """

    level: Level
    code: str
    message: str
    latitude: float
    longitude: float
    subject: str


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


def _check_position(latitude: float, longitude: float, *, where: str) -> None:
    """Refuse a coordinate that cannot be on the earth, naming the polygon it came from."""
    for name, value, limit in (
        ("latitude", latitude, 90.0),
        ("longitude", longitude, 180.0),
    ):
        if not math.isfinite(value) or not -limit <= value <= limit:
            raise ConstraintRefusal(f"{where}: {name} {value!r} is outside -{limit:g}..{limit:g}")


def _plane(reference_latitude: float, point: Position) -> tuple[float, float]:
    """Project a position to nautical miles east and north of one reference latitude.

    The plane is local on purpose: over a leg or two of a coastal race the error is smaller than
    the rounding of a chart position, and over a degree it is not — see the module docstring.
    """
    latitude, longitude = point
    return (
        longitude * NM_PER_DEGREE * math.cos(math.radians(reference_latitude)),
        latitude * NM_PER_DEGREE,
    )


def _cross(
    origin: tuple[float, float], first: tuple[float, float], second: tuple[float, float]
) -> float:
    """Twice the signed area: positive when `second` is left of `origin -> first`."""
    return (first[0] - origin[0]) * (second[1] - origin[1]) - (first[1] - origin[1]) * (
        second[0] - origin[0]
    )


def _sign(value: float) -> int:
    """-1, 0 or 1, with a tolerance that keeps a floating-point hair off the zero."""
    if abs(value) <= 1e-9:
        return 0
    return 1 if value > 0 else -1


def _point_in_ring(point: Position, ring: tuple[Position, ...]) -> bool:
    """Whether a position is inside a closed ring, by the even-odd rule on the local plane."""
    reference = point[0]
    x, y = _plane(reference, point)
    inside = False
    for index, corner in enumerate(ring):
        following = ring[(index + 1) % len(ring)]
        x1, y1 = _plane(reference, corner)
        x2, y2 = _plane(reference, following)
        if (y1 > y) != (y2 > y):
            crossing_x = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
            if x < crossing_x:
                inside = not inside
    return inside


def _segment_point(
    start: Position, end: Position, first: Position, second: Position
) -> Position | None:
    """Where two segments cross, or `None` when they do not.

    Standard orientation test, then the intersection is solved in the plane so the crossing can be
    reported at the place a person has to look at on the chart.
    """
    reference = (start[0] + end[0]) / 2
    ax, ay = _plane(reference, start)
    bx, by = _plane(reference, end)
    cx, cy = _plane(reference, first)
    dx, dy = _plane(reference, second)
    first_side = _sign((bx - ax) * (cy - ay) - (by - ay) * (cx - ax))
    second_side = _sign((bx - ax) * (dy - ay) - (by - ay) * (dx - ax))
    third_side = _sign((dx - cx) * (ay - cy) - (dy - cy) * (ax - cx))
    fourth_side = _sign((dx - cx) * (by - cy) - (dy - cy) * (bx - cx))
    if first_side * second_side > 0 or third_side * fourth_side > 0:
        return None
    if first_side == 0 and second_side == 0:
        # Collinear: the segments lie on one line. Only an overlap counts, and a route that runs
        # along a polygon's edge is left to the segment tests on either side of it.
        return None
    # The sides straddle, so the lines are not parallel and the denominator cannot be zero: a
    # parallel pair that shares a line was caught above, and one that does not straddles nothing.
    denominator = (bx - ax) * (dy - cy) - (by - ay) * (dx - cx)
    along = ((cx - ax) * (dy - cy) - (cy - ay) * (dx - cx)) / denominator
    latitude, longitude = start
    return (
        latitude + (end[0] - latitude) * along,
        longitude + (end[1] - longitude) * along,
    )


def _segment_hits_ring(
    start: Position, end: Position, ring: tuple[Position, ...]
) -> Position | None:
    """Where a route segment enters a polygon, or `None` when it stays outside it.

    A segment that starts inside counts as entering at its own first point: a route that begins on
    land has already crossed the shoreline, and that is worth reporting rather than hiding.
    """
    if _point_in_ring(start, ring):
        return start
    for index, corner in enumerate(ring):
        crossing = _segment_point(start, end, corner, ring[(index + 1) % len(ring)])
        if crossing is not None:
            return crossing
    return None


def _distance_to_segment(point: Position, start: Position, end: Position) -> float:
    """The shortest distance in nautical miles from a position to a segment, in the local plane."""
    reference = point[0]
    px, py = _plane(reference, point)
    ax, ay = _plane(reference, start)
    bx, by = _plane(reference, end)
    dx, dy = bx - ax, by - ay
    length_squared = dx * dx + dy * dy
    if length_squared == 0:
        return math.hypot(px - ax, py - ay)
    along = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / length_squared))
    return math.hypot(px - (ax + along * dx), py - (ay + along * dy))


def _side_of_line(point: Position, line: Line) -> int:
    """Which side of a line a position is on: positive is port of `ends[0] -> ends[1]`."""
    first, second = line.ends
    reference = point[0]
    return _sign(
        _cross(_plane(reference, first), _plane(reference, second), _plane(reference, point))
    )


def _line_crossing(positions: list[Position], line: Line) -> tuple[int, int, Position | None]:
    """The side the route starts on, the side it first arrives on, and where it crossed.

    Sides are `-1`, `0` and `1` from `_side_of_line`; `0` is a point on the line itself, which is
    skipped rather than counted, because a boat sitting on the line has not crossed it. When the
    route never leaves its first side the arrival equals the start and the point is `None` — the
    caller needs that difference to tell "never crossed" from "crossed the wrong way".
    """
    start_index = next(
        (index for index, point in enumerate(positions) if _side_of_line(point, line) != 0), None
    )
    if start_index is None:
        return 0, 0, None
    initial = _side_of_line(positions[start_index], line)
    previous = initial
    for point in positions[start_index + 1 :]:
        arriving = _side_of_line(point, line)
        if arriving == 0:
            continue
        if arriving != previous:
            return initial, arriving, point
        previous = arriving
    return initial, initial, None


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


def _obstacle_findings(positions: list[Position], obstacles: ObstacleSet) -> list[Finding]:
    """Every segment that enters a polygon, reported once per polygon at its crossing point."""
    findings: list[Finding] = []
    for start, end in zip(positions, positions[1:], strict=False):
        for obstacle in obstacles.obstacles:
            crossing = _segment_hits_ring(start, end, obstacle.ring)
            if crossing is None:
                continue
            findings.append(
                Finding(
                    level="blocking",
                    code=CROSSING_CODES[obstacle.kind],
                    message=f"the route crosses {obstacle.kind} at {obstacle.name}",
                    latitude=crossing[0],
                    longitude=crossing[1],
                    subject=obstacle.name,
                )
            )
    return findings


def _rounding_findings(positions: list[Position], marks: tuple[RoundMark, ...]) -> list[Finding]:
    """The side each stated mark was passed on, and the marks the route never came near."""
    findings: list[Finding] = []
    for mark in marks:
        latitude, longitude = mark.position
        if mark.rounding not in ("port", "starboard"):
            findings.append(
                Finding(
                    level="warning",
                    code="rounding_not_stated",
                    message=(
                        f"no rounding side is recorded for {mark.name}, so the route was not "
                        "checked against it"
                    ),
                    latitude=latitude,
                    longitude=longitude,
                    subject=mark.name,
                )
            )
            continue
        nearest = min(
            (
                (_distance_to_segment(mark.position, start, end), start, end)
                for start, end in zip(positions, positions[1:], strict=False)
            ),
            key=lambda candidate: candidate[0],
        )
        if nearest[0] > ROUNDING_RADIUS_NM:
            findings.append(
                Finding(
                    level="blocking",
                    code="mark_not_rounded",
                    message=(
                        f"the route never came within {ROUNDING_RADIUS_NM:g} NM of {mark.name}; "
                        "a mark that is not rounded is not a pass"
                    ),
                    latitude=latitude,
                    longitude=longitude,
                    subject=mark.name,
                )
            )
            continue
        # The mark's side of the track: positive means left of the boat, which is the port side.
        reference = mark.position[0]
        cross = _cross(
            _plane(reference, nearest[1]),
            _plane(reference, nearest[2]),
            _plane(reference, mark.position),
        )
        passed = "port" if cross > 0 else "starboard"
        if _sign(cross) == 0 or passed != mark.rounding:
            side = "the wrong side: straight through it" if _sign(cross) == 0 else f"to {passed}"
            required = f"{mark.name} must be left to {mark.rounding}"
            findings.append(
                Finding(
                    level="blocking",
                    code="wrong_rounding_side",
                    message=f"{required}, and the route passes it {side}",
                    latitude=latitude,
                    longitude=longitude,
                    subject=mark.name,
                )
            )
    return findings


def _line_findings(
    positions: list[Position],
    *,
    start_line: Line | None,
    finish_line: Line | None,
    marks: tuple[RoundMark, ...],
) -> list[Finding]:
    """Both lines, each crossed the way the course runs: toward the first mark, away from the last.

    A start line is crossed with the pre-start side behind the boat; a finish line is crossed
    leaving the course side. So the side the route must *begin* on is the side away from the
    course for the start and the course side for the finish, and the two are the same test seen
    from either end of the race.
    """
    findings: list[Finding] = []
    for line, where, course_side, leaving in (
        (start_line, "start line", marks[0].position if marks else None, False),
        (finish_line, "finish line", marks[-1].position if marks else None, True),
    ):
        if line is None:
            continue
        middle = (
            (line.ends[0][0] + line.ends[1][0]) / 2,
            (line.ends[0][1] + line.ends[1][1]) / 2,
        )
        if course_side is None:
            findings.append(
                Finding(
                    level="blocking",
                    code="line_without_course",
                    message=(
                        f"a {where} was given but the course has no marks, so the direction the "
                        "race crosses it cannot be decided"
                    ),
                    latitude=middle[0],
                    longitude=middle[1],
                    subject=where,
                )
            )
            continue
        course = _side_of_line(course_side, line)
        if course == 0:
            raise ConstraintRefusal(
                f"{where}: the course mark that decides the line's side lies on the line itself, "
                "so the direction cannot be decided; move the line or the mark"
            )
        # Start: begin away from the course and cross toward it. Finish: the other way round.
        expected_start = course if leaving else -course
        initial, _arrived, point = _line_crossing(positions, line)
        if initial == 0:
            code, message = (
                "line_not_crossed",
                f"the route lies on the {where} and never crosses it",
            )
        elif initial != expected_start:
            # The first point off the line is already on the side the race leaves from: the route
            # began past the line, and whatever it does afterwards is not a start or a finish.
            code = "line_already_passed" if point is None else "line_crossed_backwards"
            message = (
                f"the route begins past the {where} and never crosses it"
                if point is None
                else f"the route crosses the {where} from the side the race leaves it on"
            )
        elif point is None:
            code, message = "line_not_crossed", f"the route never crosses the {where}"
        else:
            continue
        findings.append(
            Finding(
                level="blocking",
                code=code,
                message=message,
                latitude=point[0] if point is not None else middle[0],
                longitude=point[1] if point is not None else middle[1],
                subject=where,
            )
        )
    return findings


def check(
    positions: list[Position],
    *,
    obstacles: ObstacleSet | None,
    mask: LandGrid | None = None,
    marks: tuple[RoundMark, ...] = (),
    start_line: Line | None = None,
    finish_line: Line | None = None,
) -> Validation:
    """Check a route against the land grid, the polygons, the marks' sides and the two lines.

    `obstacles=None` is the honest "there is no polygon file" case and `mask=None` the honest "the
    grid did not load" one: each says in a warning what was not looked at, and they are separate
    because they are different sources with different limits.
    """
    if len(positions) < 2:
        raise ConstraintRefusal(
            "a route needs at least two positions; with one point there is nothing to check"
        )
    for latitude, longitude in positions:
        _check_position(latitude, longitude, where="the route")
    findings: list[Finding] = []
    if obstacles is not None:
        findings.extend(_obstacle_findings(positions, obstacles))
    if mask is not None:
        findings.extend(_mask_findings(positions, mask))
    if obstacles is None and mask is None:
        findings.append(
            Finding(
                level="warning",
                code="land_not_checked",
                message=(
                    "land and shoal boundaries were not checked: no obstacle file is configured "
                    "(CONSTRAINTS_PATH) and the land grid could not be read. This route was only "
                    "checked against the course and its lines"
                ),
                latitude=positions[0][0],
                longitude=positions[0][1],
                subject="land",
            )
        )
    elif obstacles is None:
        findings.extend(_shoal_findings(positions))
    findings.extend(_rounding_findings(positions, marks))
    findings.extend(
        _line_findings(positions, start_line=start_line, finish_line=finish_line, marks=marks)
    )
    return Validation(
        findings=tuple(findings),
        checked_against=_checked_against(obstacles, mask),
        positions=len(positions),
    )


def _checked_against(obstacles: ObstacleSet | None, mask: LandGrid | None) -> CheckedAgainst | None:
    """Name everything the findings were computed against, or nothing when nothing could be."""
    sources: list[ObstacleSet | LandGrid] = [
        entry for entry in (obstacles, mask) if entry is not None
    ]
    if not sources:
        return None
    if len(sources) == 1:
        return CheckedAgainst(source=sources[0].source, retrieved_at=sources[0].retrieved_at)
    return CheckedAgainst(
        source=" and ".join(entry.source for entry in sources),
        retrieved_at=min(entry.retrieved_at for entry in sources),
    )


def _length_nm(start: Position, end: Position) -> float:
    """A segment's length in nautical miles, on the same local plane the rest of the module uses."""
    ax, ay = _plane(start[0], start)
    bx, by = _plane(start[0], end)
    return math.hypot(bx - ax, by - ay)


def _first_land_crossing(start: Position, end: Position, mask: LandGrid) -> Position | None:
    """Where a segment enters land and comes back out of it, or `None` when it never does.

    The segment is sampled every `LAND_SAMPLE_NM`, and only a run of at least `LAND_MIN_SAMPLES`
    land samples with water on both sides counts: one sample is a corner clip, and a segment whose
    own ends are land is a mark placed on the shoreline rather than a route across an island.
    """
    steps = max(1, math.ceil(_length_nm(start, end) / LAND_SAMPLE_NM))
    samples = [
        (
            start[0] + (end[0] - start[0]) * index / steps,
            start[1] + (end[1] - start[1]) * index / steps,
        )
        for index in range(steps + 1)
    ]
    on_land = [mask.is_land(latitude, longitude) for latitude, longitude in samples]
    index = 0
    while index < len(samples):
        if not on_land[index]:
            index += 1
            continue
        run_start = index
        while index < len(samples) and on_land[index]:
            index += 1
        run_length = index - run_start
        if run_start > 0 and index < len(samples) and run_length >= LAND_MIN_SAMPLES:
            return samples[run_start]
    return None


def _mask_findings(positions: list[Position], mask: LandGrid) -> list[Finding]:
    """Every segment the land grid says crosses land, once per segment at its first land sample."""
    findings: list[Finding] = []
    for start, end in zip(positions, positions[1:], strict=False):
        crossing = _first_land_crossing(start, end, mask)
        if crossing is None:
            continue
        findings.append(
            Finding(
                level="blocking",
                code="crosses_land",
                message=(
                    "the route crosses land at this point: the "
                    f"{mask.source} calls the 1 km cell land"
                ),
                latitude=crossing[0],
                longitude=crossing[1],
                subject="land",
            )
        )
    return findings


def _shoal_findings(positions: list[Position]) -> list[Finding]:
    """The kinds a land grid cannot see, warned about when no polygon file is configured."""
    return [
        Finding(
            level="warning",
            code="shoals_not_checked",
            message=(
                "shoal and restricted-area boundaries were not checked: no obstacle file is "
                "configured (CONSTRAINTS_PATH), so only land was, from the GLOBE 1 km grid"
            ),
            latitude=positions[0][0],
            longitude=positions[0][1],
            subject="shoals",
        )
    ]
