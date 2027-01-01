"""The leg walk: advance along one leg, step by step, reading a weather series as it goes.

Split out of the fixed-track evaluator (SCRUM-1515). The walk reads the series at the boat's own
place and time, re-chooses the sail at each step and checks the water under the chord. It has no
view of marks or the schedule: the evaluator owns the plan loop and the models.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import TYPE_CHECKING

from app.depth_mask import DepthGrid
from app.land_mask import LandGrid
from app.polars import PolarTable
from app.sail_rules import SailRule, preferred_sail

if TYPE_CHECKING:
    from app.evaluate import Conditions, ConditionsAt, LatLon

# The water under a leg is read this often: about 18 m, finer than the walk's own step at any speed
# a keelboat makes, so a headland or a shoal narrower than that is the only thing it can miss.
WATER_CHECK_NM = 0.01
# A mark may sit on the shoreline, and the land grid's own cell is about 0.54 nm wide, so the water
# this close to either mark is not the leg's to judge. The route check makes the same allowance: it
# never samples a start mark (SCRUM-1107).
MARK_CLEAR_NM = 0.6
# A long leg costs a lookup per step, so the count is capped: past this the check is coarser rather
# than the plan slower. Six hundred miles still reads every two hundred metres.
MAX_WATER_CHECKS = 5_000


@dataclass(frozen=True)
class LegWalk:
    """One leg walked step by step: how long it took, what the boat read at its end, where the
    series ran out under it, and the sails it chose on the way (SCRUM-1103, SCRUM-1104)."""

    seconds: float
    end: Conditions
    short_at: datetime | None
    # The sail in force when the leg ends, the changes made after it started — each with the rule,
    # the seconds since the leg's start and the miles along it — and the first change the margin
    # refused, if one was refused.
    sail: SailRule | None = None
    changes: tuple[tuple[SailRule, float, float], ...] = ()
    suppressed: tuple[SailRule, SailRule, float, float] | None = None


def _ground_speed_for(
    reading: Conditions, leg_bearing: float, polar: PolarTable, factor: float
) -> float:
    """The speed made good on this heading with one reading: the polar, the sail and the drift."""
    twa = abs(((leg_bearing - reading.wind_from_deg + 180.0) % 360.0) - 180.0)
    boat_speed, _ = polar.speed(twa, reading.wind_knots)
    along = reading.current_drift_knots * math.cos(
        math.radians(reading.current_set_deg - leg_bearing)
    )
    return boat_speed * factor + along


class SailAlong:
    """The sail one leg flies, re-chosen at every step of the walk (SCRUM-1104).

    ADR 0005, use case 2: the sail is assessed along the leg, not once at its start, and changes
    when the next one beats the one in force by more than the change margin. The margin is the
    change penalty, so a sail that is a hundredth of a knot faster than the one up does not come
    down; a change the margin refused is remembered, with the gain and the place, so the plan can
    say it happened.

    One table lookup per step is the whole cost: the crossover table is nine bands and the polar is
    already being read there, so a finer walk does not spend a second search.
    """

    def __init__(
        self,
        leg_bearing: float,
        polar: PolarTable,
        rules: Sequence[SailRule],
        in_force: SailRule,
        change_margin: float,
        leg: int,
        start_moment: datetime,
        inventory: Sequence[str] | None = None,
        leg_nm: float = 0.0,
        sail_change_penalty_seconds: int = 0,
    ) -> None:
        self.start_moment = start_moment
        self.leg_bearing = leg_bearing
        self.polar = polar
        self.rules = rules
        self.in_force = in_force
        self.change_margin = change_margin
        self.leg = leg
        self.inventory = inventory
        self.leg_nm = leg_nm
        self.sail_change_penalty_seconds = sail_change_penalty_seconds
        self.changes: list[tuple[SailRule, float, float]] = []
        self.suppressed: tuple[SailRule, SailRule, float, float] | None = None

    def speed(self, reading: Conditions, moment: datetime, covered_nm: float) -> float:
        """The speed made good here, after choosing the sail this reading earns."""
        twa = abs(((self.leg_bearing - reading.wind_from_deg + 180.0) % 360.0) - 180.0)
        candidate = preferred_sail(self.rules, twa, reading.wind_knots, self.inventory)
        if candidate is not None and candidate.sail != self.in_force.sail:
            covering = [rule for rule in self.rules if rule.covers(twa, reading.wind_knots)]
            current = next((rule for rule in covering if rule.sail == self.in_force.sail), None)
            # A sail outside its own band is not worth keeping whatever the margin says, because
            # there is nothing to compare it with; that is the leg's starting choice too.
            if current is None or self._earns_change(current, candidate, reading, covered_nm):
                self.in_force = candidate
                self.changes.append(
                    (candidate, (moment - self.start_moment).total_seconds(), covered_nm)
                )
            elif candidate.factor > current.factor and self.suppressed is None:
                self.suppressed = (
                    candidate,
                    current,
                    candidate.factor - current.factor,
                    covered_nm,
                )
        return _ground_speed_for(reading, self.leg_bearing, self.polar, self.in_force.factor)

    def _earns_change(
        self,
        current: SailRule,
        candidate: SailRule,
        reading: Conditions,
        covered_nm: float,
    ) -> bool:
        """Whether a change beats the margin and still pays after the crew's sail-change time.

        The crew's sail-change time (SCRUM-1206) is charged once per change: the rest of the leg at
        the candidate's speed plus the penalty must beat the rest of the leg at the current sail's
        speed. A zero penalty leaves the margin alone, which is the check the plan always ran.
        """
        if not candidate.factor > current.factor + self.change_margin:
            return False
        if self.sail_change_penalty_seconds <= 0 or self.leg_nm <= 0:
            return True
        remaining = max(0.0, self.leg_nm - covered_nm)
        now = _ground_speed_for(reading, self.leg_bearing, self.polar, current.factor)
        after = _ground_speed_for(reading, self.leg_bearing, self.polar, candidate.factor)
        # The candidate is the faster sail, so it never makes less good than the current one: when
        # the current sail cannot get there at all, any change is worth making.
        if now <= 0:
            return True
        seconds_now = remaining / now * 3600.0
        seconds_after = remaining / after * 3600.0 + self.sail_change_penalty_seconds
        return seconds_after < seconds_now


def _walk_series(
    leg_nm: float,
    series: ConditionsAt,
    started_at: datetime,
    step_seconds: float,
    speed_for: Callable[[Conditions, datetime, float], float],
) -> LegWalk:
    """Advance along a leg in steps, reading the series at the boat's own place and time each step.

    A forecast is not one reading (SCRUM-1103): the boat's moment decides which hours hold it, and
    the series interpolates between the two either side — speed linearly, direction the short way
    round the compass — so a leg longer than a model hour is sailed on the wind that was there.
    The space question is answered with the nearest cell the series has, which for a posted point
    series is the one place it was fetched at.

    `speed_for` answers with the speed the boat makes on the reading it is given, and may choose a
    new sail as it goes (SCRUM-1104). `short_at` is the first moment the boat is past the series.
    Nothing is stood in as a zero there: the series holds its nearest hour, and the leg says the
    forecast is short.
    """
    covered = 0.0
    elapsed = 0.0
    moment = started_at
    reading = series.at(moment)
    short_at: datetime | None = None
    while covered < leg_nm:
        speed = speed_for(reading, moment, covered)
        if not math.isfinite(speed) or speed <= 0:
            raise ValueError(
                f"the leg cannot be made good: {speed:.2f} kn over the ground where the boat is"
            )
        advance = min(speed * step_seconds / 3600.0, leg_nm - covered)
        covered += advance
        elapsed += advance / speed * 3600.0
        moment = started_at + timedelta(seconds=elapsed)
        reading = series.at(moment)
        if short_at is None and not series.covers(moment):
            short_at = moment
    return LegWalk(seconds=elapsed, end=reading, short_at=short_at)


def _water_refusal(
    land: LandGrid | None,
    depth: DepthGrid | None,
    start: LatLon,
    end: LatLon,
    leg_nm: float,
    *,
    strict: bool = False,
) -> str | None:
    """The first point of the leg the boat cannot sail over, or `None` for open water (SCRUM-1107).

    The two grids are the ones the route check reads, and the water close to either mark is not
    judged: a mark the course states may sit at the shoreline, and the leg is read between them.
    Water a grid does not cover is not a refusal — the depth recording has boxes, and outside them
    there is no answer to give, which is not the same as a shoal.
    """
    if land is None and depth is None:
        return None
    steps = min(MAX_WATER_CHECKS, max(1, math.ceil(leg_nm / WATER_CHECK_NM)))
    needed = None if depth is None else depth.required_m
    clear = min(MARK_CLEAR_NM, leg_nm / 3)
    for step in range(1, steps):
        share = step / steps
        # The marks' own water is left out, so a start on a rock is not a leg over land.
        if share * leg_nm < clear or (1 - share) * leg_nm < clear:
            continue
        latitude = start[0] + (end[0] - start[0]) * share
        longitude = start[1] + (end[1] - start[1]) * share
        if land is not None and land.is_land(latitude, longitude):
            return (
                f"the track crosses land at {latitude:.4f}, {longitude:.4f}, "
                f"where the {land.source} calls it shore"
            )
        if depth is not None and needed is not None:
            covered = depth.covers(latitude, longitude)
            found = depth.shallow(latitude, longitude) if covered else None
            if covered and found is not None and found < needed:
                return (
                    f"the water is {found:.1f} m deep at {latitude:.4f}, {longitude:.4f}, "
                    f"shallower than the {needed:.1f} m this boat needs"
                )
            # The baseline plan uses known-depth water only (SCRUM-1419): outside every box, or
            # inside one with no depth area, is unknown depth and not a clear leg.
            if strict and (not covered or found is None):
                return (
                    f"the depth recording has no data at {latitude:.4f}, {longitude:.4f}, "
                    "so the baseline plan does not use this leg"
                )
    return None


def _walk_seconds(leg_nm: float, ground_speed_knots: float, step_seconds: float) -> float:
    """Advance along a leg in fixed steps and return how long it took, in seconds.

    The last step is shortened to land exactly on the mark, so a leg never overshoots its arrival
    the way a plain `while remaining > 0` loop does.
    """
    step_nm = ground_speed_knots * step_seconds / 3600.0
    covered = 0.0
    elapsed = 0.0
    while covered < leg_nm:
        advance = min(step_nm, leg_nm - covered)
        covered += advance
        elapsed += advance / ground_speed_knots * 3600.0
    return elapsed
