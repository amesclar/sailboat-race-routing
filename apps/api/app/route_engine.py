"""The isochrone search itself: one call from a start mark to the finish (SCRUM-996)."""

from __future__ import annotations

import math
from collections.abc import Sequence
from datetime import datetime, timedelta

from app.boat_tuning import LABEL_TACK_GYBE_PENALTY, TACK_GYBE_PENALTY_SECONDS_MAX
from app.depth_mask import DepthGrid
from app.evaluate import (
    CHANGE_MARGIN,
    SailRule,
    bearing_deg,
    choose_sail,
    round_to_second,
)
from app.geo import distance_nm
from app.land_mask import LandGrid
from app.manoeuvres import turn_kind
from app.polars import PolarTable
from app.route_checks import (
    _first_land,
    _first_shallow,
    _Shallow,
    depth_warnings,
    land_warnings,
    route_points,
)
from app.route_geometry import (
    DEFAULT_CELL_NM,
    DEFAULT_HEADING_STEP_DEG,
    DEFAULT_MAX_EVALUATIONS,
    DEFAULT_MAX_STEPS,
    DEFAULT_MAX_TURN_DEG,
    DEFAULT_STEP_SECONDS,
    FINISH_ARRIVAL_SLACK_NM,
    MAX_ABSOLUTE_LATITUDE,
    MAX_HORIZON_SECONDS,
    MIN_GROUND_SPEED_KNOTS,
    TWA_EDGE_EPS_DEG,
    LatLon,
    Route,
    VectorField,
    _advance,
    _cell,
    _fan,
    _ground_vector,
    _Node,
    _path_nm,
    _twa,
    shortest_step_seconds,
)


def route(
    start: tuple[str, float, float],
    finish: tuple[str, float, float],
    polar: PolarTable,
    field: VectorField,
    *,
    starts_at: datetime,
    step_seconds: float = DEFAULT_STEP_SECONDS,
    heading_step_deg: float = DEFAULT_HEADING_STEP_DEG,
    max_turn_deg: float = DEFAULT_MAX_TURN_DEG,
    cell_nm: float = DEFAULT_CELL_NM,
    max_steps: int = DEFAULT_MAX_STEPS,
    max_evaluations: int = DEFAULT_MAX_EVALUATIONS,
    sail_factor: float = 1.0,
    land: LandGrid | None = None,
    depth: DepthGrid | None = None,
    conditions_note: str | None = None,
    rules: Sequence[SailRule] | None = None,
    in_force: SailRule | None = None,
    change_margin: float = CHANGE_MARGIN,
    inventory: Sequence[str] | None = None,
    leg: int = 1,
    strict_depth: bool = False,
    tack_gybe_penalty_seconds: float = 0.0,
) -> Route:
    """Expand a frontier from `start` until it reaches `finish`, and return the path it came by.

    Every refusal names the limit it hit or the number that cannot be used, because a router that
    returns a route it could not sail is worse than one that stops: the crew cannot tell the two
    apart from the output.

    `sail_factor` scales the polar by one sail held over the search: a caller with no table passes
    the factor it wants, and the line found is the line that sail gives.

    `rules` makes the search choose a sail at every step, not once a leg (SCRUM-1082). A step is
    priced with the sail its own reading and course call for, keeping the sail in force unless
    another beats it by `change_margin`: a boat carried into water where the wind pays can fly the
    kite inside a leg, and one that is headed can drop it again. `in_force` is the sail the leg
    starts with, `inventory` the sails the boat carries, and `leg` is the number the refusal names.
    The route reports the sails it flew in `sails`, in order of first use, so a plan never claims
    one sail for a leg that changed.

    The choice is per step rather than per heading on purpose: a step is two minutes, so a boat
    still changes sail inside a leg as the wind it reads by place changes, and the loop that tries
    five headings stays as cheap as it is without a table.

    `land` is the grid every admitted step is sampled against: a candidate that enters a cell it
    calls land is dropped, counted, and named in the warnings with the grid and the point, so a
    detour has an explanation. The start and the finish are not sampled — a race may put a mark on
    the shoreline — and without a grid at all the route says land was not checked rather than
    implying clear water.

    `depth` is the same test for water: a candidate that enters a cell whose recorded depth is
    below the boat's draft times three is dropped and named with its depth and the draft, and a
    cell inside the grid with no recorded depth is refused rather than read as clear (SCRUM-845). A
    point outside the grid is not checked, and the route says how many samples it could not check.
    With `strict_depth` a point outside the grid is refused as unknown depth too, which is the
    baseline plan's rule (SCRUM-1419).

    `tack_gybe_penalty_seconds` prices each turn that crosses the wind's axis (SCRUM-1207): a tack
    through the bow or a gybe through dead downwind adds the boat's time to the arrival at the next
    point, while a turn on one side of the wind is free. The first heading from the start mark is
    not a manoeuvre. A zero penalty leaves the route as it was, and a route that charged one names
    the count and the seconds in its warnings.
    """
    if starts_at.tzinfo is None or starts_at.utcoffset() is None:
        raise ValueError("starts_at must carry a timezone; times are stored and compared in UTC")
    if not math.isfinite(step_seconds) or not 0 < step_seconds <= 3600:
        raise ValueError(f"step {step_seconds!r} must be between 0 and 3600 seconds")
    if not math.isfinite(heading_step_deg) or not 0 < heading_step_deg <= 90:
        raise ValueError(f"heading step {heading_step_deg!r} must be above 0 and at most 90°")
    if not math.isfinite(max_turn_deg) or not 0 <= max_turn_deg <= 180:
        raise ValueError(f"max turn {max_turn_deg!r} must be between 0 and 180°")
    if not math.isfinite(cell_nm) or cell_nm <= 0:
        raise ValueError(f"cell {cell_nm!r} must be a positive number of nautical miles")
    if max_steps < 1:
        raise ValueError(f"max steps {max_steps} must be at least 1")
    shortest = shortest_step_seconds(polar, cell_nm)
    if step_seconds < shortest:
        raise ValueError(
            f"a step of {step_seconds:g} s moves at most "
            f"{step_seconds * max(speed for row in polar.speeds for speed in row) / 3600:.3f} NM "
            f"at this polar's fastest speed, less than the {cell_nm:g} NM grid, so every arrival "
            f"falls in the cell before it and the frontier cannot advance; the shortest step this "
            f"grid can record is {shortest} s"
        )
    if step_seconds * max_steps > MAX_HORIZON_SECONDS:
        raise ValueError(
            f"a horizon of {max_steps} steps of {step_seconds:g} s is "
            f"{step_seconds * max_steps / 3600:g} h, beyond the "
            f"{MAX_HORIZON_SECONDS / 3600:g} h a plan may look ahead"
        )
    if max_evaluations < 1:
        raise ValueError(f"max evaluations {max_evaluations} must be at least 1")
    if not math.isfinite(sail_factor) or sail_factor <= 0:
        raise ValueError(f"sail factor {sail_factor!r} must be a positive number")
    if rules is not None and not rules:
        raise ValueError("the crossover table is empty; a heading cannot be given a sail")
    if not math.isfinite(change_margin) or not 0 <= change_margin < 1:
        raise ValueError(f"change margin {change_margin} must be at least 0 and below 1")
    if not math.isfinite(tack_gybe_penalty_seconds) or not (
        0 <= tack_gybe_penalty_seconds <= TACK_GYBE_PENALTY_SECONDS_MAX
    ):
        raise ValueError(
            f"{LABEL_TACK_GYBE_PENALTY} must be between 0 and "
            f"{TACK_GYBE_PENALTY_SECONDS_MAX} seconds, not {tack_gybe_penalty_seconds}"
        )

    start_lat, start_lon = start[1], start[2]
    finish_lat, finish_lon = finish[1], finish[2]
    for name, latitude, longitude in (
        (start[0], start_lat, start_lon),
        (finish[0], finish_lat, finish_lon),
    ):
        if abs(latitude) > MAX_ABSOLUTE_LATITUDE:
            raise ValueError(
                f"'{name}' is at {latitude:.1f}°; a route is not computed beyond "
                f"±{MAX_ABSOLUTE_LATITUDE:.0f}°"
            )
        if not -180 <= longitude <= 180:
            raise ValueError(f"'{name}' is at longitude {longitude}, which is outside -180–180°")
    total = distance_nm((start_lat, start_lon), (finish_lat, finish_lon))
    if total < 1e-6:
        raise ValueError(f"'{start[0]}' and '{finish[0]}' are the same position; there is no route")

    opening = bearing_deg((start_lat, start_lon), (finish_lat, finish_lon))
    opening_reading = field.at(start_lat, start_lon, starts_at)
    opening_twa = _twa(opening, opening_reading.wind_from_deg)
    opening_polar, opening_outside = polar.speed(opening_twa, opening_reading.wind_knots)
    opening_speed = opening_polar * sail_factor

    nodes: list[_Node] = [
        _Node(
            latitude=start_lat,
            longitude=start_lon,
            arrived_at=starts_at,
            parent=None,
            heading_deg=round(opening, 2),
            twa_deg=round(opening_twa, 2),
            tws_knots=round(opening_reading.wind_knots, 2),
            wind_from_deg=round(opening_reading.wind_from_deg, 2),
            boat_speed_knots=round(opening_speed, 3),
            ground_speed_knots=round(opening_speed, 3),
            outside_range=opening_outside,
            sail=in_force,
        )
    ]
    frontier: list[int] = [0]
    # The start's own cell is reached at the gun: nothing there can be reached earlier.
    reached: dict[tuple[int, int, int], datetime] = {
        (0, 0, _tack_side(opening, opening_reading.wind_from_deg)): starts_at
    }
    candidates = 0
    dominated = 0
    refused = 0
    polar_refused = 0
    land_refused = 0
    land_at: LatLon | None = None
    shallow_refused = 0
    dry_refused = 0
    shallow_at: _Shallow | None = None
    dry_at: _Shallow | None = None
    depth_unchecked = 0
    outside_count = 1 if opening_outside else 0
    step = 0
    arrival: int | None = None
    finish_at: datetime | None = None

    while step < max_steps and arrival is None:
        best_at: datetime | None = None
        best: _Node | None = None
        next_frontier: list[int] = []
        for parent in frontier:
            here = nodes[parent]
            moment = here.arrived_at
            towards = bearing_deg((here.latitude, here.longitude), (finish_lat, finish_lon))
            reading = field.at(here.latitude, here.longitude, moment)
            sail = in_force
            factor = sail_factor
            if rules is not None:
                # One choice a step, from the reading where the boat is and the course it is making
                # towards the mark, measured against the sail this position was reached with.
                sail = choose_sail(
                    rules,
                    _twa(towards, reading.wind_from_deg),
                    reading.wind_knots,
                    here.sail,
                    change_margin,
                    leg,
                    inventory,
                )
                factor = sail.factor
            for offset, heading in enumerate(_fan(towards, heading_step_deg, max_turn_deg)):
                candidates += 1
                if candidates > max_evaluations:
                    raise ValueError(
                        f"the frontier needed more than {max_evaluations} candidates without "
                        "reaching the finish; the candidate cap is the job budget, and a bigger "
                        "one is a different question"
                    )
                twa = _twa(heading, reading.wind_from_deg)
                # A heading inside the polar's own edge cannot be held (SCRUM-1479): the table
                # would clamp it to the edge speed and let the search sail straight into the
                # wind. Refuse it so an upwind leg tacks and a downwind leg gybes instead.
                if twa < polar.twa[0] - TWA_EDGE_EPS_DEG or twa > polar.twa[-1] + TWA_EDGE_EPS_DEG:
                    polar_refused += 1
                    continue
                east, north = _ground_vector(heading, polar, reading, factor)
                ground = math.hypot(east, north)
                if ground < MIN_GROUND_SPEED_KNOTS:
                    refused += 1
                    continue
                advance = ground * step_seconds / 3600.0
                # A turn that crosses the wind's axis costs the boat its tack/gybe time at the
                # next point (SCRUM-1207). The first heading from the start mark is not a turn.
                penalty_seconds = 0.0
                if tack_gybe_penalty_seconds > 0 and parent != 0:
                    kind = turn_kind(
                        here.heading_deg,
                        here.twa_deg,
                        round(heading, 2),
                        round(twa, 2),
                    )
                    if kind is not None:
                        penalty_seconds = tack_gybe_penalty_seconds
                next_arrival = moment + timedelta(seconds=step_seconds + penalty_seconds)
                boat, outside = polar.speed(twa, reading.wind_knots)
                outside_count += int(outside)
                remaining_here = distance_nm(
                    (here.latitude, here.longitude), (finish_lat, finish_lon)
                )
                closing = ground
                if offset != 0:
                    # A heading other than the direct one closes on the mark at the part of its
                    # ground vector that points at it. On an upwind finish the direct heading is
                    # refused, so the boat crosses the line on a legal tack instead
                    # (SCRUM-1479).
                    toward_rad = math.radians(towards)
                    closing = east * math.sin(toward_rad) + north * math.cos(toward_rad)
                slack = FINISH_ARRIVAL_SLACK_NM if offset == 0 else 0.0
                if remaining_here <= advance + slack and closing >= MIN_GROUND_SPEED_KNOTS:
                    # The mark is reachable inside this step: the last leg is a straight line to
                    # it, so the arrival is exact and never overshoots. For a heading other than
                    # the direct one, the time is the distance left over the closing speed. The
                    # finish itself is not sampled — a mark on the shoreline sits in a cell the
                    # grid calls land, and refusing it would refuse the race's own finish — but
                    # the water between here and it is, so the last hop cannot cut a point either.
                    hit = (
                        None
                        if land is None
                        else _first_land(
                            (here.latitude, here.longitude),
                            (finish_lat, finish_lon),
                            land,
                            include_end=False,
                        )
                    )
                    if hit is not None:
                        land_refused += 1
                        land_at = land_at or hit
                        continue
                    if depth is not None:
                        shallow, unchecked = _first_shallow(
                            (here.latitude, here.longitude),
                            (finish_lat, finish_lon),
                            depth,
                            include_end=False,
                            strict=strict_depth,
                        )
                        depth_unchecked += unchecked
                        if shallow is not None:
                            if shallow.depth_m is None:
                                dry_refused += 1
                                dry_at = dry_at or shallow
                            else:
                                shallow_refused += 1
                                shallow_at = shallow_at or shallow
                            continue
                    arrived = round_to_second(
                        moment
                        + timedelta(seconds=remaining_here / closing * 3600 + penalty_seconds)
                    )
                    if best_at is None or arrived < best_at:
                        best_at, best = (
                            arrived,
                            _Node(
                                latitude=finish_lat,
                                longitude=finish_lon,
                                arrived_at=arrived,
                                parent=parent,
                                heading_deg=round(heading, 2),
                                twa_deg=round(twa, 2),
                                tws_knots=round(reading.wind_knots, 2),
                                wind_from_deg=round(reading.wind_from_deg, 2),
                                boat_speed_knots=round(boat, 3),
                                ground_speed_knots=round(ground, 3),
                                outside_range=outside,
                                sail=sail,
                            ),
                        )
                    continue
                track = (math.degrees(math.atan2(east, north)) + 360.0) % 360.0
                latitude, longitude = _advance(here.latitude, here.longitude, track, advance)
                node = _Node(
                    latitude=latitude,
                    longitude=longitude,
                    arrived_at=next_arrival,
                    parent=parent,
                    heading_deg=round(heading, 2),
                    twa_deg=round(twa, 2),
                    tws_knots=round(reading.wind_knots, 2),
                    wind_from_deg=round(reading.wind_from_deg, 2),
                    boat_speed_knots=round(boat, 3),
                    ground_speed_knots=round(ground, 3),
                    outside_range=outside,
                    sail=sail,
                )
                # A boat on the other tack in the same cell is not dominated by this one: it
                # points differently and can hold a course this one cannot (SCRUM-1479).
                key = (
                    *_cell(latitude, longitude, start_lat, start_lon, cell_nm),
                    _tack_side(heading, reading.wind_from_deg),
                )
                record = reached.get(key)
                if record is not None and next_arrival >= record:
                    # Another position reaches this cell no later, and a boat behind at the same
                    # place has no better water ahead, so it cannot win: drop it before the next
                    # step. The comparison is the arrival time, never the distance still to go.
                    dominated += 1
                    continue
                hit = (
                    None
                    if land is None
                    else _first_land((here.latitude, here.longitude), (latitude, longitude), land)
                )
                if hit is not None:
                    # The grid calls this cell land: the candidate is refused before it joins the
                    # frontier, so the detour is the route. Dropping it after the cell was recorded
                    # would let land dominate the water on either side of it.
                    land_refused += 1
                    land_at = land_at or hit
                    continue
                if depth is not None:
                    shallow, unchecked = _first_shallow(
                        (here.latitude, here.longitude),
                        (latitude, longitude),
                        depth,
                        strict=strict_depth,
                    )
                    depth_unchecked += unchecked
                    if shallow is not None:
                        # Too shallow, or no depth recorded: refused before the cell is recorded
                        # for the same reason land is, so a shallow cannot dominate the water
                        # beside it.
                        if shallow.depth_m is None:
                            dry_refused += 1
                            dry_at = dry_at or shallow
                        else:
                            shallow_refused += 1
                            shallow_at = shallow_at or shallow
                        continue
                reached[key] = next_arrival
                nodes.append(node)
                next_frontier.append(len(nodes) - 1)
        if best is not None:
            nodes.append(best)
            arrival = len(nodes) - 1
            finish_at = best_at
        frontier = next_frontier
        step += 1

    if arrival is None or finish_at is None:
        blocked = f"{refused} candidates could not make ground"
        if polar_refused:
            blocked += (
                f", {polar_refused} sat inside the polar's {polar.twa[0]:g}–{polar.twa[-1]:g}° edge"
            )
        if land is not None and land_refused:
            blocked += f", {land_refused} ran into land on the {land.source}"
        if depth is not None and (shallow_refused or dry_refused):
            blocked += (
                f", {shallow_refused + dry_refused} were in water too shallow for the "
                f"boat's draft on the {depth.source}"
            )
        raise ValueError(
            f"the frontier did not reach '{finish[0]}' in {max_steps} steps of {step_seconds:g} s "
            f"({blocked}); the horizon is {max_steps} steps, and a longer one is a different plan"
        )

    selected: list[_Node] = []
    cursor: int | None = arrival
    while cursor is not None:
        node = nodes[cursor]
        selected.append(node)
        cursor = node.parent
    selected.reverse()

    # The turns the selected line charged for (SCRUM-1207): a turn at every point after the first
    # heading, using the same rule the search priced.
    tacks = 0
    gybes = 0
    for before, after in zip(selected[1:], selected[2:], strict=False):
        kind = turn_kind(before.heading_deg, before.twa_deg, after.heading_deg, after.twa_deg)
        if kind == "tack":
            tacks += 1
        elif kind == "gybe":
            gybes += 1

    # The sails the line was sailed with, in the order they first appear. Taken from the selected
    # path rather than from the search, so a candidate that was dropped names nothing.
    sails: list[str] = []
    changes: list[tuple[str, float, float, datetime]] = []
    for before, after in zip(selected, selected[1:], strict=False):
        if after.sail is not None and after.sail.sail not in sails:
            sails.append(after.sail.sail)
        if (
            before.sail is not None
            and after.sail is not None
            and after.sail.sail != before.sail.sail
        ):
            changes.append((after.sail.sail, after.latitude, after.longitude, after.arrived_at))
    first_sail = selected[0].sail.sail if selected and selected[0].sail is not None else None
    if first_sail is not None:
        if first_sail in sails:
            sails.remove(first_sail)
        sails.insert(0, first_sail)

    points = route_points(selected)

    warnings: list[str] = []
    warnings.append(field.describe())
    warnings.append(
        f"the route is the fastest path found on a {cell_nm:g} NM grid at {heading_step_deg:g}° "
        "heading steps; a finer grid is a different, more expensive answer"
    )
    warnings.extend(land_warnings(land, land_refused, land_at))
    warnings.extend(
        depth_warnings(
            depth,
            shallow_refused=shallow_refused,
            shallow_at=shallow_at,
            dry_refused=dry_refused,
            dry_at=dry_at,
            depth_unchecked=depth_unchecked,
        )
    )
    if polar_refused:
        warnings.append(
            f"{polar_refused} candidate headings sat inside the polar's {polar.twa[0]:g}–"
            f"{polar.twa[-1]:g}° edge and were refused: the boat cannot hold them, so the route "
            "tacks or gybes instead"
        )
    if outside_count:
        warnings.append(
            f"{outside_count} of {candidates} candidate readings sat outside the polar's grid and "
            "were priced at the table's edge rather than interpolated"
        )
    if refused:
        warnings.append(
            f"{refused} candidate headings could not be made good — the current ran as fast as the "
            "boat — and were dropped rather than given a zero speed"
        )
    if dominated:
        warnings.append(
            f"{dominated} candidate positions were dominated — another position reached their cell "
            "no later, so they were dropped before the next step rather than expanded"
        )
    if rules is not None and len(sails) > 1:
        warnings.append(
            f"the sail was re-chosen at each step with a {change_margin:g} margin, so this leg "
            f"flew {', '.join(sails)} rather than one sail throughout"
        )
    if tack_gybe_penalty_seconds > 0 and (tacks or gybes):
        counts: list[str] = []
        if tacks:
            counts.append(f"{tacks} tack{'' if tacks == 1 else 's'}")
        if gybes:
            counts.append(f"{gybes} gybe{'' if gybes == 1 else 's'}")
        charged = (tacks + gybes) * tack_gybe_penalty_seconds
        warnings.append(
            f"{' and '.join(counts)} charged the tack/gybe time of "
            f"{tack_gybe_penalty_seconds:g} s each, {charged:g} s added to the route"
        )
    if conditions_note:
        warnings.append(conditions_note)

    return Route(
        field=field.describe(),
        points=tuple(points),
        distance_nm=round(_path_nm(points), 4),
        duration_seconds=round((finish_at - starts_at).total_seconds(), 3),
        arrived_at=finish_at,
        steps=step,
        candidates=candidates,
        refused=refused,
        warnings=tuple(warnings),
        sails=tuple(sails),
        sail_changes=tuple(changes),
    )


def _tack_side(heading_deg: float, wind_from_deg: float) -> int:
    """Which side of the wind a heading is on: 0 for starboard, 1 for port (SCRUM-1479)."""
    delta = ((heading_deg - wind_from_deg + 180.0) % 360.0) - 180.0
    return 0 if delta >= 0 else 1
