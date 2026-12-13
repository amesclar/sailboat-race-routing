"""The plane the route check works on: a local Mercator, and the ring and segment tests.

Points become nautical miles east and north of a chosen centre, with the scale fixed at that centre,
so a course drawn as a rhumb line stays straight and a nautical mile there is one. The distortion
grows with the square of the distance from the centre, which is why each test projects around the
feature it is testing rather than around the first point of the route.

A ring the check cannot test — one that spans the antimeridian or crosses itself — is refused by
name when the polygon is built: a ring that wraps the date line has an extent 360 degrees wide, and
a ring that crosses itself has an inside the even-odd rule would invent (SCRUM-1004).
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from app.geo import EARTH_RADIUS_NM

Position = tuple[float, float]


@dataclass(frozen=True)
class Line:
    """A start or finish line: the two ends the SI stakes it between."""

    ends: tuple[Position, Position]


class ConstraintRefusal(ValueError):
    """A polygon file or a route the check cannot use, refused by naming what is wrong.

    A refusal is not a finding: the check did not run, and nothing here may be read as "clear".
    """


def _check_position(latitude: float, longitude: float, *, where: str) -> None:
    """Refuse a coordinate that cannot be on the earth, naming the polygon it came from."""
    for name, value, limit in (
        ("latitude", latitude, 90.0),
        ("longitude", longitude, 180.0),
    ):
        if not math.isfinite(value) or not -limit <= value <= limit:
            raise ConstraintRefusal(f"{where}: {name} {value!r} is outside -{limit:g}..{limit:g}")


def _project(centre: Position, point: Position) -> tuple[float, float]:
    """Project a position to nautical miles east and north of `centre`, on a local Mercator.

    Mercator, not a flat lat/lon plane, because a course is drawn as a rhumb line between two
    chart positions and Mercator is the projection where that line stays straight: a route that
    runs along a line, or a mark exactly on it, keeps its exact answer instead of drifting a few
    metres with the latitude. The scale is fixed at the centre, so one nautical mile there is one
    nautical mile; away from the centre the error grows with the square of the distance, which is
    why each test projects around the feature it is testing rather than around the first point of
    the route.
    """
    latitude, longitude = map(math.radians, point)
    origin_latitude, origin_longitude = map(math.radians, centre)
    scale = EARTH_RADIUS_NM * math.cos(origin_latitude)
    return (
        scale * (longitude - origin_longitude),
        scale * (_mercator(latitude) - _mercator(origin_latitude)),
    )


def _mercator(latitude: float) -> float:
    """The Mercator northing for a latitude in radians, which makes a rhumb line straight."""
    return math.log(math.tan(math.pi / 4 + latitude / 2))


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


def _box(start: Position, end: Position) -> tuple[float, float, float, float]:
    """The latitude and longitude extent of a segment, as south, west, north, east."""
    return (
        min(start[0], end[0]),
        min(start[1], end[1]),
        max(start[0], end[0]),
        max(start[1], end[1]),
    )


def _boxes_overlap(
    first: tuple[float, float, float, float], second: tuple[float, float, float, float]
) -> bool:
    """Whether two extents meet. Touching counts, because a corner can be on the edge."""
    return (
        first[0] <= second[2]
        and second[0] <= first[2]
        and first[1] <= second[3]
        and second[1] <= first[3]
    )


def _refuse_bad_ring(where: str, ring: tuple[Position, ...]) -> None:
    """Refuse a ring the check cannot test: one spanning the antimeridian or crossing itself.

    Both are reported by name rather than tested anyway: a ring that wraps the date line has an
    extent 360° wide, and a ring that crosses itself has an inside the even-odd rule would invent.
    """
    longitudes = [corner[1] for corner in ring]
    if max(longitudes) - min(longitudes) > 180.0:
        raise ConstraintRefusal(
            f"{where} spans the antimeridian, which this check cannot test; split it "
            "into one polygon per side of the date line"
        )
    corners = [_project(ring[0], corner) for corner in ring]
    total = len(corners)
    # The edges sorted by their west end, so a pair is tested only where their longitudes meet. A
    # chart ring runs to thousands of corners, and testing every pair of them is tens of millions
    # of comparisons: this sweep is what keeps a coastline loadable.
    edges: list[tuple[float, float, float, Position, Position, int]] = []
    for index in range(total):
        first = corners[index]
        following = corners[(index + 1) % total]
        if first == following:
            continue
        edges.append(
            (
                min(first[0], following[0]),
                max(first[0], following[0]),
                max(first[1], following[1]),
                first,
                following,
                index,
            )
        )
    edges.sort(key=lambda edge: edge[0])
    for position, edge in enumerate(edges):
        for other in edges[position + 1 :]:
            if other[0] > edge[1]:
                break
            adjacent = (edge[5] + 1) % total == other[5] or (other[5] + 1) % total == edge[5]
            if adjacent:
                continue
            if min(edge[3][1], edge[4][1]) > other[2] or min(other[3][1], other[4][1]) > edge[2]:
                continue
            if _segments_cross(edge[3], edge[4], other[3], other[4]):
                raise ConstraintRefusal(
                    f"{where} crosses itself, so which side is inside cannot be decided; "
                    "split it into simple polygons"
                )


def _segments_cross(
    first: tuple[float, float],
    second: tuple[float, float],
    third: tuple[float, float],
    fourth: tuple[float, float],
) -> bool:
    """Whether two segments of a projected ring cross, by the four orientation tests."""
    first_side = _sign(_cross(first, second, third))
    second_side = _sign(_cross(first, second, fourth))
    third_side = _sign(_cross(third, fourth, first))
    fourth_side = _sign(_cross(third, fourth, second))
    return first_side * second_side < 0 and third_side * fourth_side < 0


def _point_in_ring(point: Position, ring: tuple[Position, ...]) -> bool:
    """Whether a position is inside a closed ring, by the even-odd rule on the local plane."""
    x, y = _project(point, point)
    inside = False
    for index, corner in enumerate(ring):
        following = ring[(index + 1) % len(ring)]
        x1, y1 = _project(point, corner)
        x2, y2 = _project(point, following)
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
    centre = ((start[0] + end[0]) / 2, (start[1] + end[1]) / 2)
    ax, ay = _project(centre, start)
    bx, by = _project(centre, end)
    cx, cy = _project(centre, first)
    dx, dy = _project(centre, second)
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


def _in_a_hole(point: Position, holes: tuple[tuple[Position, ...], ...]) -> bool:
    """Whether a position is inside one of an obstacle's holes, which is water, not obstacle."""
    return any(_point_in_ring(point, hole) for hole in holes)


def _segment_hits_ring(
    start: Position,
    end: Position,
    ring: tuple[Position, ...],
    holes: tuple[tuple[Position, ...], ...] = (),
) -> Position | None:
    """Where a route segment enters a polygon, or `None` when it stays outside it.

    A segment that starts inside counts as entering at its own first point: a route that begins on
    land has already crossed the shoreline, and that is worth reporting rather than hiding. A hole
    is water (SCRUM-956): a segment that starts in one stays clear while it is inside it, and the
    hit is where it leaves the hole for the shallow area around it.
    """
    if _point_in_ring(start, ring):
        if not _in_a_hole(start, holes):
            return start
        for hole in holes:
            if not _point_in_ring(start, hole):
                continue
            for index, corner in enumerate(hole):
                crossing = _segment_point(start, end, corner, hole[(index + 1) % len(hole)])
                if crossing is not None:
                    return crossing
        return None
    for index, corner in enumerate(ring):
        crossing = _segment_point(start, end, corner, ring[(index + 1) % len(ring)])
        if crossing is not None and not _in_a_hole(crossing, holes):
            return crossing
    return None


def _distance_to_segment(point: Position, start: Position, end: Position) -> float:
    """The shortest distance in nautical miles from a position to a segment, in the local plane."""
    px, py = _project(point, point)
    ax, ay = _project(point, start)
    bx, by = _project(point, end)
    dx, dy = bx - ax, by - ay
    length_squared = dx * dx + dy * dy
    if length_squared == 0:
        return math.hypot(px - ax, py - ay)
    along = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / length_squared))
    return math.hypot(px - (ax + along * dx), py - (ay + along * dy))


def _side_of_line(point: Position, line: Line) -> int:
    """Which side of a line a position is on: positive is port of `ends[0] -> ends[1]`."""
    first, second = line.ends
    return _sign(_cross(_project(point, first), _project(point, second), _project(point, point)))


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
