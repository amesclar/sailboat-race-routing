"""The wind around the boat: where a leg reads it, and how a step reads between the probes.

The field used to be one series, so a twenty-mile leg pointed east planned on the gun's wind for its
whole length. The spike SCRUM-1081 named the options; the owner chose the probes, and this is that
choice (SCRUM-1082).

Each leg reads the wind at five places: its start mark, three miles ahead on the leg's bearing,
three miles at thirty degrees either side of that bearing, and six miles dead ahead. The points are
read before the search and deduplicated, so a mark shared by two legs is one probe and its own air.
The search then reads the nearest two probes and blends them by distance, the rule the current
stations already use, so a step costs two lookups in memory and never a network call.

What this is not: the probes are five points, not a grid. A line that bends towards a probe is
following a reading the model gave at that point, and the space between probes is interpolation
rather than measurement. The field says so in its own sentence, which names the count, the spacing
and the model cell behind it.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime

from weather_core.vectors.blend import heading_and_speed, heading_components

from app.evaluate import Conditions, bearing_deg
from app.geo import distance_nm
from app.route_geometry import CurrentPlaces, LatLon, _advance
from app.weather_records import WindSample, _wind_at

# The probes a leg is given, as the owner chose them: near enough that a leg of a few miles reads
# the air it will sail, and far enough that a header on the way to the mark shows up before the boat
# is in it. The three near probes and the far one are 3 and 6 miles out, at 30° either side.
PROBE_NEAR_NM = 3.0
PROBE_FAR_NM = 6.0
PROBE_ANGLE_DEG = 30.0

# How many probes answer one step. Two is the fewest that interpolates rather than jumping from one
# reading to the next, and it is the count the current stations are already blended at.
PROBE_BLEND = 2

# Probes closer than this are one place: the far probe of one leg and the start of the next can land
# on the same water, and a reading fetched twice is quota spent for the same numbers.
PROBE_DUPLICATE_NM = 0.05

# The model cell each probe is one reading of, in the words the docs use. A probe is never a
# measurement, and the route's sentence must not let a step of blended probes look finer than this.
PROBE_CELL_NOTE = "each probe is one model cell, HRRR's 3 km or GFS's 13 km when HRRR misses"


def probe_points(marks: Sequence[tuple[str, float, float]]) -> tuple[LatLon, ...]:
    """The places a course reads its wind, in order and without duplicates.

    A course of `n` marks has at most `4n - 3` probes: each leg contributes its start mark and three
    points ahead of it, and the marks are shared. The start mark is always first, because it is the
    one reading the plan already has at the gun.
    """
    points: list[LatLon] = []
    for (_, from_lat, from_lon), (_, to_lat, to_lon) in zip(marks, marks[1:], strict=False):
        bearing = bearing_deg((from_lat, from_lon), (to_lat, to_lon))
        for reach, offset in (
            (0.0, 0.0),
            (PROBE_NEAR_NM, -PROBE_ANGLE_DEG),
            (PROBE_NEAR_NM, 0.0),
            (PROBE_NEAR_NM, PROBE_ANGLE_DEG),
            (PROBE_FAR_NM, 0.0),
        ):
            point = _advance(from_lat, from_lon, bearing + offset, reach)
            if not any(distance_nm(point, seen) < PROBE_DUPLICATE_NM for seen in points):
                points.append(point)
    return tuple(points)


@dataclass(frozen=True)
class WindProbe:
    """One place the wind was read, and the series it answered with."""

    latitude: float
    longitude: float
    samples: tuple[WindSample, ...]


@dataclass(frozen=True)
class ProbeField:
    """The wind of the probes blended by place, and the current blended by place as before.

    `places` is the CO-OPS field the current already came from; it is not optional because a probe
    carries wind alone, so a step with no station to read holds `held`'s current and says how often
    it had to — the same rule `PlaceField` follows, kept so a held vector never looks sampled.
    """

    probes: tuple[WindProbe, ...]
    places: CurrentPlaces
    held: Conditions
    # Probes the fetch could not answer. They are left out of the field rather than refusing the
    # plan: one land cell must not cost the crew their course, and the sentence names the count.
    missing: int = 0
    missed: list[str] = field(default_factory=list)

    def near(self, latitude: float, longitude: float) -> tuple[tuple[float, WindProbe], ...]:
        """The probes that answer a step: the nearest ones, nearest first."""
        ranked = sorted(
            (
                (distance_nm((latitude, longitude), (probe.latitude, probe.longitude)), probe)
                for probe in self.probes
            ),
            key=lambda pair: pair[0],
        )
        return tuple(ranked[:PROBE_BLEND])

    def at(self, latitude: float, longitude: float, moment: datetime) -> Conditions:
        """The blended wind at this place and moment, with the current of the water it is in."""
        reading = self._wind(latitude, longitude, moment)
        current = self.places.at(latitude, longitude, moment)
        if current is None:
            self.missed.append(f"{latitude:.3f}, {longitude:.3f}")
            return replace(
                reading,
                current_set_deg=self.held.current_set_deg,
                current_drift_knots=self.held.current_drift_knots,
            )
        return replace(
            reading, current_set_deg=current.set_deg, current_drift_knots=current.drift_knots
        )

    def _wind(self, latitude: float, longitude: float, moment: datetime) -> Conditions:
        """The nearest probes blended as vectors, so two directions average the short way round.

        A blend that cancels to nothing is not a wind: it is two readings that disagree exactly, and
        a vector of zero would be refused by `Conditions`. The nearest probe answers there instead,
        which is the only reading at that place the model actually gave.
        """
        east = north = weight_total = 0.0
        for distance, probe in self.near(latitude, longitude):
            sample = _wind_at(probe.samples, moment)
            weight = 1.0 / max(distance, 0.1)
            sample_east, sample_north = heading_components(sample.knots, sample.from_deg + 180.0)
            east += sample_east * weight
            north += sample_north * weight
            weight_total += weight
        knots, towards = heading_and_speed(east / weight_total, north / weight_total)
        if knots < 0.01:
            nearest = _wind_at(self.near(latitude, longitude)[0][1].samples, moment)
            return replace(self.held, wind_from_deg=nearest.from_deg, wind_knots=nearest.knots)
        return replace(
            self.held, wind_from_deg=round((towards + 180.0) % 360.0, 2), wind_knots=round(knots, 2)
        )

    def describe(self) -> str:
        """What was read, how far apart, how it is read between, and what could not be read."""
        if len(self.probes) == 1:
            sentence = (
                "conditions: wind read at one probe, so it is that one reading over the whole "
                f"course; {PROBE_CELL_NOTE}"
            )
        else:
            sentence = (
                f"conditions: wind read at {len(self.probes)} probes — each leg's start mark, "
                f"{PROBE_NEAR_NM:g} NM ahead, {PROBE_NEAR_NM:g} NM at {PROBE_ANGLE_DEG:g}° either "
                f"side and {PROBE_FAR_NM:g} NM dead ahead — and each step reads the "
                f"{PROBE_BLEND} nearest, blended by distance; {PROBE_CELL_NOTE}"
            )
        if self.missing:
            sentence += (
                f"; {self.missing} probe(s) could not be read and were left out of the field"
            )
        sentence += f"; {self.places.describe()}"
        if self.missed:
            sentence += (
                f"; no station was within range at {len(self.missed)} point(s), and the reading "
                "at the gun was held there for the current"
            )
        return sentence
