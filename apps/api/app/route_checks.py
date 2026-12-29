"""The checks along a leg: the first land, the rounding points and the shallow water, and the
sentences they make (SCRUM-996)."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

from app.depth_mask import DepthGrid
from app.geo import distance_nm
from app.land_mask import LandGrid
from app.route_geometry import LAND_SAMPLE_NM, ROUNDING_GAP_NM, LatLon, Rounding, RoutePoint, _Node


def _first_land(
    start: LatLon, end: LatLon, land: LandGrid, *, include_end: bool = True
) -> LatLon | None:
    """The first point of a step the grid calls land, or `None` when the step stays in water.

    Sampled at `LAND_SAMPLE_NM`, the spacing the route check uses, so a step cannot jump a cell
    between two samples even at twenty knots. The start is never sampled: it was admitted by the
    step before it, or it is the start mark, which a race may place on the shoreline.

    `include_end=False` is the last straight line to the finish, whose own cell is allowed to be
    land for the same reason.
    """
    steps = max(1, math.ceil(distance_nm(start, end) / LAND_SAMPLE_NM))
    last = steps if include_end else steps - 1
    for index in range(1, last + 1):
        latitude = start[0] + (end[0] - start[0]) * index / steps
        longitude = start[1] + (end[1] - start[1]) * index / steps
        if land.is_land(latitude, longitude):
            return latitude, longitude
    return None


def _rounding_points(
    marks: Sequence[tuple[str, float, float]], sides: Sequence[str | None]
) -> tuple[tuple[tuple[str, float, float], ...], tuple[Rounding, ...]]:
    """The point each leg is solved between, and the marks whose side moved it.

    A mark the course gives a side for is passed on that side rather than through: the point is
    `ROUNDING_GAP_NM` off the mark, square to the direction the boat travels as it goes by — the
    bisector of the two legs that meet there — so both segments pass it the same way and the route
    check's own cross product agrees. The first and last marks stay where they are: a route begins
    and ends on them, and a side stated for either is reported rather than sailed.
    """
    points = list(marks)
    roundings: list[Rounding] = []
    for index in range(1, len(marks) - 1):
        side = sides[index]
        if side not in ("port", "starboard"):
            continue
        name = marks[index][0]
        gate = _gate(marks[index - 1], marks[index], marks[index + 1], side)
        points[index] = (name, gate[0], gate[1])
        roundings.append(
            Rounding(name=name, side=side, latitude=gate[0], longitude=gate[1], index=index)
        )
    return tuple(points), tuple(roundings)


def _gate(
    before: tuple[str, float, float],
    mark: tuple[str, float, float],
    after: tuple[str, float, float],
    side: str,
) -> LatLon:
    """The point a mark is rounded at: `ROUNDING_GAP_NM` off it, on the side the boat passes it.

    The direction the boat travels as it goes by is the bisector of the two legs that meet at the
    mark; the point is placed square to it. For `port` the mark is left on the boat's left, so the
    point sits to its right, and `starboard` is the other way. A course that runs dead straight
    through the mark has no bisector, so the leg it arrives on is the direction.
    """
    east, north = _direction(before, mark)
    out_east, out_north = _direction(mark, after)
    course_east, course_north = east + out_east, north + out_north
    length = math.hypot(course_east, course_north)
    if length < 1e-6:
        course_east, course_north = east, north
    else:
        course_east, course_north = course_east / length, course_north / length
    # Square to the direction travelled, to the right of it: (north, -east).
    right_east, right_north = course_north, -course_east
    sign = 1.0 if side == "port" else -1.0
    gap_east = sign * ROUNDING_GAP_NM * right_east
    gap_north = sign * ROUNDING_GAP_NM * right_north
    latitude = mark[1] + gap_north / 60.0
    longitude = mark[2] + gap_east / (60.0 * math.cos(math.radians(mark[1])))
    return latitude, longitude


def _direction(
    start: tuple[str, float, float], end: tuple[str, float, float]
) -> tuple[float, float]:
    """The unit vector a leg travels, in east and north, or zero when it does not move."""
    north = end[1] - start[1]
    east = (end[2] - start[2]) * math.cos(math.radians(start[1]))
    length = math.hypot(east, north)
    if length == 0:
        return (0.0, 0.0)
    return (east / length, north / length)


def _rounding_warnings(
    marks: Sequence[tuple[str, float, float]],
    sides: Sequence[str | None],
    roundings: tuple[Rounding, ...],
    labels: Sequence[str],
) -> list[str]:
    """What the route says about the marks whose side it was given.

    A mark with no stated side says nothing (SCRUM-1033): most marks in a race carry none, and a
    sentence listing them buried the marks that matter. A mark is named by its number, `Mnn`, the
    way the schedule, the CSV, the GPX and both PDF tables name it, so one warning and the file
    about the same mark read the same (SCRUM-1031, SCRUM-1462).
    """
    messages = [
        f"the rounding side on '{labels[index]}' is not sailed: a route begins and ends on the "
        "mark it is planned from, so that mark's side is the route check's finding, not this "
        "route's"
        for index in (0, len(marks) - 1)
        if index < len(marks) and sides[index] in ("port", "starboard")
    ]
    for rounding in roundings:
        messages.append(
            f"{labels[rounding.index]} must be left to {rounding.side}: the route rounds it "
            f"{ROUNDING_GAP_NM:g} NM off the mark on that side, so the line passes it rather than "
            "through it"
        )
    return messages


@dataclass(frozen=True)
class _Shallow:
    """The first sampled point too shallow for the boat, and the depth recorded there.

    `depth_m` is `None` when the grid is inside its box but records no depth area: that is a
    refusal too, because an answer the source did not give is not clear water (SCRUM-845).
    """

    latitude: float
    longitude: float
    depth_m: float | None


def _first_shallow(
    start: LatLon,
    end: LatLon,
    depth: DepthGrid,
    *,
    include_end: bool = True,
    strict: bool = False,
) -> tuple[_Shallow | None, int]:
    """The first point of a step that is too shallow, and how many points it could not check.

    Sampled at `LAND_SAMPLE_NM`, the spacing the land test and the route check use, so a step
    cannot jump a cell between two samples. The start is never sampled for the same reason it is not
    sampled for land: it was admitted by the step before it, or it is the mark the race set there.
    `include_end=False` is the last straight line to the finish, whose own cell is allowed to be
    shallow for the same reason a mark may sit on the shoreline.

    With `strict`, water with no recorded depth is refused as well — outside every box or inside one
    with no depth area — because the baseline plan uses known-depth water only (SCRUM-1419).
    Without it, unknown water is not checked and is counted, which is the alternate plan's rule.
    """
    steps = max(1, math.ceil(distance_nm(start, end) / LAND_SAMPLE_NM))
    last = steps if include_end else steps - 1
    unchecked = 0
    for index in range(1, last + 1):
        latitude = start[0] + (end[0] - start[0]) * index / steps
        longitude = start[1] + (end[1] - start[1]) * index / steps
        if not depth.covers(latitude, longitude):
            if strict:
                return _Shallow(latitude=latitude, longitude=longitude, depth_m=None), unchecked
            unchecked += 1
            continue
        found = depth.shallow(latitude, longitude)
        if found is None or found < depth.required_m:
            return _Shallow(latitude=latitude, longitude=longitude, depth_m=found), unchecked
    return None, unchecked


def land_warnings(land: LandGrid | None, land_refused: int, land_at: LatLon | None) -> list[str]:
    """What the answer says about the land check it made, or did not make."""
    warnings: list[str] = []
    if land is None:
        warnings.append(
            "land was not checked: no land grid was given, so this route may cross a headland"
        )
    elif land_refused and land_at is not None:
        warnings.append(
            f"{land_refused} candidate headings were dropped where the {land.source} calls the "
            f"cell land — the first at {land_at[0]:.4f}, {land_at[1]:.4f} — so the line goes round "
            "that water rather than across it. The grid is about a kilometre across and sees "
            "nothing smaller than a cell"
        )
    return warnings


def depth_warnings(
    depth: DepthGrid | None,
    *,
    shallow_refused: int,
    shallow_at: _Shallow | None,
    dry_refused: int,
    dry_at: _Shallow | None,
    depth_unchecked: int,
) -> list[str]:
    """What the answer says about the depth check: water gone round, and water it could not test."""
    warnings: list[str] = []
    if depth is None:
        warnings.append(
            "water depth was not checked: no depth grid was given for the boat's draft, so this "
            "route may cross a shoal"
        )
    else:
        if shallow_refused and shallow_at is not None:
            warnings.append(
                f"{shallow_refused} candidate headings were dropped where the water is shallower "
                f"than this boat needs — the first at {shallow_at.latitude:.4f}, "
                f"{shallow_at.longitude:.4f}, where the {depth.source} records "
                f"{shallow_at.depth_m:g} m and a draft of "
                f"{depth.draft_m:g} m needs {depth.required_m:g} m (draft times 3) — so the line "
                "goes round that water rather than across it"
            )
        if dry_refused and dry_at is not None:
            warnings.append(
                f"{dry_refused} candidate headings were dropped where the {depth.source} records "
                f"no depth area — the first at {dry_at.latitude:.4f}, {dry_at.longitude:.4f} — "
                "because a cell with no answer is not clear water"
            )
        if depth_unchecked:
            warnings.append(
                f"water depth was not checked at {depth_unchecked} sampled points outside the "
                f"{depth.source} grid, so a shoal there is not in this answer"
            )
    return warnings


def route_points(selected: Sequence[_Node]) -> list[RoutePoint]:
    """The line the search found, as the points a reader sees: one per node, in order."""
    return [
        RoutePoint(
            index=position,
            latitude=node.latitude,
            longitude=node.longitude,
            arrived_at=node.arrived_at,
            heading_deg=node.heading_deg,
            twa_deg=node.twa_deg,
            tws_knots=node.tws_knots,
            wind_from_deg=node.wind_from_deg,
            boat_speed_knots=node.boat_speed_knots,
            ground_speed_knots=node.ground_speed_knots,
            outside_range=node.outside_range,
        )
        for position, node in enumerate(selected, start=1)
    ]
