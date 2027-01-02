"""The questions the route check answers, and the sentences it answers them with.

The check answers four questions about a list of positions — does a segment cross a polygon, was a
mark left on the side the SI names, did the route cross the start line the right way and the finish
line the right way — and nothing else. A mask hit is a *transit*, not a touch: the route has to
enter land and come back out of it inside one segment (SCRUM-1004).
"""

from __future__ import annotations

import math

from app.constraint_geometry import (
    ConstraintRefusal,
    Line,
    Position,
    _box,
    _boxes_overlap,
    _check_position,
    _cross,
    _distance_to_segment,
    _in_a_hole,
    _line_crossing,
    _point_in_ring,
    _project,
    _segment_hits_ring,
    _side_of_line,
    _sign,
)
from app.constraint_obstacles import (
    CROSSING_CODES,
    Anchor,
    CheckedAgainst,
    Finding,
    ObstacleSet,
    RoundMark,
    Validation,
)
from app.gaps import GAP_CODE, DepthCoverage, find_gaps
from app.land_mask import LandGrid
from app.plan_waypoints import Waypoint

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

# What each obstacle kind is called in a waypoint-level finding (SCRUM-1421).
_AREA_WORDS: dict[str, str] = {
    "land": "land",
    "shoal": "a shoal",
    "restricted": "a restricted area",
}


def _obstacle_findings(positions: list[Position], obstacles: ObstacleSet) -> list[Finding]:
    """Every segment that enters a polygon, reported once per polygon at its crossing point."""
    findings: list[Finding] = []
    for position, (start, end) in enumerate(zip(positions, positions[1:], strict=False), start=1):
        segment = _box(start, end)
        for obstacle in obstacles.obstacles:
            if not _boxes_overlap(segment, obstacle.bbox):
                # A segment outside the polygon's own extent cannot enter it, and a coastline's
                # thousands of edges are the reason this is asked before any of them is.
                continue
            crossing = _segment_hits_ring(start, end, obstacle.ring, obstacle.holes)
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
                    anchor=Anchor(kind="leg", id=str(position)),
                )
            )
    return findings


def _waypoint_findings(waypoints: tuple[Waypoint, ...], obstacles: ObstacleSet) -> list[Finding]:
    """Waypoints that lie inside a polygon: a waypoint-level finding anchored to its own id.

    A leg finding is anchored to the leg between two marks; a waypoint the user put inside a
    restricted area or on a shoal is a different object and says so (SCRUM-1421).
    """
    findings: list[Finding] = []
    for waypoint in waypoints:
        point = (waypoint.latitude, waypoint.longitude)
        for obstacle in obstacles.obstacles:
            if not _point_in_ring(point, obstacle.ring) or _in_a_hole(point, obstacle.holes):
                continue
            findings.append(
                Finding(
                    level="blocking",
                    code=CROSSING_CODES[obstacle.kind],
                    message=(
                        f"waypoint {waypoint.id} lies inside "
                        f"{_AREA_WORDS.get(obstacle.kind, obstacle.kind)} at {obstacle.name}"
                    ),
                    latitude=point[0],
                    longitude=point[1],
                    subject=obstacle.name,
                    evidence=f"the waypoint position is inside the {obstacle.kind} polygon",
                    anchor=Anchor(kind="waypoint", id=waypoint.id),
                )
            )
    return findings


def _rounding_findings(positions: list[Position], marks: tuple[RoundMark, ...]) -> list[Finding]:
    """The marks the route never came near, and one review line for the sides it did not sail.

    A mark with no stated side is not a finding (SCRUM-1033): most marks in a race carry none, so a
    list of them buried the marks that matter. A stated side the route could not sail — because the
    water on that side is not the water the chart shows — is one line naming every such mark, and
    it does not block: the plan is made and the line travels with it.

    A mark is named by its number when the course gives it one (SCRUM-1031): the check, the plan
    and the files then name the same mark the same way. `subject` keeps the mark's own name, so a
    screen can still group the findings by the mark the crew typed in.
    """
    findings: list[Finding] = []
    mismatched: list[tuple[RoundMark, str]] = []
    for position, mark in enumerate(marks, start=1):
        latitude, longitude = mark.position
        named = mark.label or mark.name
        number = mark.number if mark.number is not None else position
        if mark.rounding not in ("port", "starboard"):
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
                        f"the route never came within {ROUNDING_RADIUS_NM:g} NM of {named}; "
                        "a mark that is not rounded is not a pass"
                    ),
                    latitude=latitude,
                    longitude=longitude,
                    subject=mark.name,
                    anchor=Anchor(kind="mark", id=mark.label or f"M{number:02d}"),
                )
            )
            continue
        # The mark's side of the track: positive means left of the boat, which is the port side.
        cross = _cross(
            _project(mark.position, nearest[1]),
            _project(mark.position, nearest[2]),
            _project(mark.position, mark.position),
        )
        passed = "port" if cross > 0 else "starboard"
        if _sign(cross) == 0 or passed != mark.rounding:
            mismatched.append(
                (mark, "straight through it" if _sign(cross) == 0 else f"to {passed}")
            )
    if mismatched:
        first, _ = mismatched[0]
        first_number = first.number if first.number is not None else marks.index(first) + 1
        named = ", ".join(mark.label or mark.name for mark, _ in mismatched)
        findings.append(
            Finding(
                level="warning",
                code="rounding_side_mismatch",
                message=f"Please review {named} — the rounding side does not match the chart",
                latitude=first.position[0],
                longitude=first.position[1],
                subject=first.name,
                evidence="; ".join(
                    f"{mark.label or mark.name}: the course says {mark.rounding}, the route passes "
                    f"{side}"
                    for mark, side in mismatched
                ),
                anchor=Anchor(kind="mark", id=first.label or f"M{first_number:02d}"),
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
    last_leg = max(1, len(positions) - 1)
    for line, where, course_side, leaving, leg in (
        (start_line, "start line", marks[0].position if marks else None, False, 1),
        (
            finish_line,
            "finish line",
            marks[-1].position if marks else None,
            True,
            last_leg,
        ),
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
                    anchor=Anchor(kind="leg", id=str(leg)),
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
                anchor=Anchor(kind="leg", id=str(leg)),
            )
        )
    return findings


def check(
    positions: list[Position],
    *,
    obstacles: ObstacleSet | None,
    mask: LandGrid | None = None,
    depth: DepthCoverage | None = None,
    marks: tuple[RoundMark, ...] = (),
    start_line: Line | None = None,
    finish_line: Line | None = None,
    waypoints: tuple[Waypoint, ...] = (),
) -> Validation:
    """Check a route against the land grid, the polygons, the marks' sides and the two lines.

    `obstacles=None` is the honest "there is no polygon file" case and `mask=None` the honest "the
    grid did not load" one: each says in a warning what was not looked at, and they are separate
    because they are different sources with different limits. `depth` adds the pre-flight's gaps
    (SCRUM-944): the legs the depth recording does not cover are named as warnings, and the route
    is still reported as it is, because a gap never blocks a plan. `waypoints` adds waypoint-level
    findings for a waypoint inside a polygon (SCRUM-1421).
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
        findings.extend(_waypoint_findings(waypoints, obstacles))
    if mask is not None:
        findings.extend(_mask_findings(positions, mask))
    findings.extend(_mark_land_findings(marks, obstacles, mask))
    if depth is not None:
        findings.extend(_gap_findings(positions, depth))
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
                anchor=Anchor(kind="leg", id="1"),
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
    ax, ay = _project(start, start)
    bx, by = _project(start, end)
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


def _mark_land_findings(
    marks: tuple[RoundMark, ...], obstacles: ObstacleSet | None, mask: LandGrid | None
) -> list[Finding]:
    """Every mark that sits on land, once per mark (SCRUM-1135).

    A leg's land crossing ignores a land run that touches a segment's end, which leaves a mark
    placed on the shoreline or inside an island unreported. The mark's own position is therefore
    tested here: against the land grid and against every land polygon outside its holes, so one
    finding names the mark and the source that called the position land.
    """
    findings: list[Finding] = []
    for position, mark in enumerate(marks, start=1):
        number = mark.number if mark.number is not None else position
        named = mark.label or mark.name
        reasons: list[str] = []
        if obstacles is not None:
            for obstacle in obstacles.obstacles:
                if obstacle.kind != "land":
                    continue
                if _point_in_ring(mark.position, obstacle.ring) and not _in_a_hole(
                    mark.position, obstacle.holes
                ):
                    reasons.append(
                        f"the mark position is inside the land polygon at {obstacle.name}"
                    )
        if mask is not None and mask.is_land(*mark.position):
            reasons.append(f"the {mask.source} calls the 1 km cell at this point land")
        if not reasons:
            continue
        findings.append(
            Finding(
                level="blocking",
                code="mark_on_land",
                message=f"{named} is on land.",
                latitude=mark.position[0],
                longitude=mark.position[1],
                subject=mark.name,
                evidence=f"{named} ({mark.name}): " + "; ".join(reasons),
                anchor=Anchor(kind="mark", id=mark.label or f"M{number:02d}"),
            )
        )
    return findings


def _mask_findings(positions: list[Position], mask: LandGrid) -> list[Finding]:
    """Every segment the land grid says crosses land, once per segment at its first land sample."""
    findings: list[Finding] = []
    for position, (start, end) in enumerate(zip(positions, positions[1:], strict=False), start=1):
        crossing = _first_land_crossing(start, end, mask)
        if crossing is None:
            continue
        findings.append(
            Finding(
                level="blocking",
                code="crosses_land",
                message="The route crosses land.",
                latitude=crossing[0],
                longitude=crossing[1],
                subject="land",
                evidence=f"the {mask.source} calls the 1 km cell at this point land",
                anchor=Anchor(kind="leg", id=str(position)),
            )
        )
    return findings


def _gap_findings(positions: list[Position], depth: DepthCoverage) -> list[Finding]:
    """The pre-flight's gaps: one warning per leg the depth recording does not cover (SCRUM-944).

    A gap is a warning by the owner's decision: the plan is offered, and the crew decides whether to
    move a waypoint. The point is the first uncovered sample, so the marker sits where the hole is.
    """
    return [
        Finding(
            level="warning",
            code=GAP_CODE,
            message=gap.message,
            latitude=gap.latitude,
            longitude=gap.longitude,
            subject=gap.source,
            evidence=gap.evidence,
            anchor=Anchor(kind="leg", id=str(gap.leg)),
        )
        for gap in find_gaps(positions, depth=depth)
    ]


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
            anchor=Anchor(kind="leg", id="1"),
        )
    ]
