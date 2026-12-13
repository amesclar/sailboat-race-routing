"""The wind around the boat: where a leg reads it, and how a step reads between the probes.

The field is tested on its own, with the current supplied as answers per position, so what the
probes do is the only thing that can explain the reading (SCRUM-1082).
"""

from __future__ import annotations

import math
from datetime import UTC, datetime

import pytest

from app.evaluate import Conditions
from app.geo import distance_nm
from app.route_wind import (
    PROBE_BLEND,
    PROBE_FAR_NM,
    PROBE_NEAR_NM,
    ProbeField,
    WindProbe,
    probe_points,
)
from app.weather import CurrentSample, WindSample

START_AT = datetime(2026, 11, 7, 16, 0, tzinfo=UTC)

# Two miles due east along 48°N, the fixture the routing tests use.
START = ("Start", 48.0, -122.0)
FINISH = ("Finish", 48.0, -121.95)

# The reading at the gun, whose current is held wherever no station reaches.
HELD = Conditions(wind_from_deg=0.0, wind_knots=10.0, current_set_deg=90.0, current_drift_knots=0.5)


def _wind(from_deg: float, knots: float) -> tuple[WindSample, ...]:
    """One hour of wind, which is all a probe needs to answer at any moment."""
    return (WindSample(at=START_AT, from_deg=from_deg, knots=knots),)


def _north_of(nm: float) -> float:
    """The latitude this many nautical miles north of the fixture's start."""
    return START[1] + nm / 60.0


class Places:
    """One current answer for every place, or none, as the field reads it."""

    def __init__(self, current: CurrentSample | None) -> None:
        self.current = current
        self.asked: list[tuple[float, float]] = []

    def at(self, latitude: float, longitude: float, moment: datetime) -> CurrentSample | None:
        self.asked.append((latitude, longitude))
        return self.current

    def describe(self) -> str:
        return "current: the CO-OPS prediction stations within 20 nm of each point"


def test_a_leg_reads_the_wind_ahead_and_to_either_side() -> None:
    """Five places a leg: its start, three miles out at 30° either way, and six miles ahead."""
    points = probe_points([START, FINISH])

    assert len(points) == 5
    assert points[0] == (START[1], START[2])
    # The leg runs due east, so every probe is that many miles from the mark it reads from.
    for point, reach in zip(
        points[1:], (PROBE_NEAR_NM, PROBE_NEAR_NM, PROBE_NEAR_NM, PROBE_FAR_NM), strict=True
    ):
        assert distance_nm((START[1], START[2]), point) == pytest.approx(reach, abs=0.01)
    # The side probes are the ones off the leg's line: one north of it, one south.
    assert points[1][0] > START[1] > points[3][0]
    assert points[2][0] == pytest.approx(START[1], abs=1e-3)


def test_a_probe_two_legs_share_is_read_once() -> None:
    """Marks three miles apart put the far probe of one leg on the near probe of the next."""
    three_nm = 3.0 / (60.0 * math.cos(math.radians(48.0)))
    marks = [
        ("A", 48.0, -122.0),
        ("B", 48.0, -122.0 + three_nm),
        ("C", 48.0, -122.0 + 2 * three_nm),
    ]

    points = probe_points(marks)

    assert len(points) == len(set(points))
    assert len(points) == 8, "two of the ten points a two-leg course makes are shared"
    assert points[0] == (48.0, -122.0)


def test_a_step_reads_the_nearest_two_probes_blended_by_distance() -> None:
    """Two readings of the same direction, blended by how far each probe is from the step."""
    field = ProbeField(
        probes=(
            WindProbe(latitude=START[1], longitude=START[2], samples=_wind(0.0, 10.0)),
            WindProbe(latitude=_north_of(2.0), longitude=START[2], samples=_wind(0.0, 14.0)),
        ),
        places=Places(CurrentSample(at=START_AT, set_deg=270.0, drift_knots=1.5)),
        held=HELD,
    )

    half_way = field.at(_north_of(1.0), START[2], START_AT)

    assert half_way.wind_from_deg == pytest.approx(0.0)
    assert half_way.wind_knots == pytest.approx(12.0)
    # The current is still the water's, read at the step and not at a probe.
    assert (half_way.current_set_deg, half_way.current_drift_knots) == (270.0, 1.5)
    assert "wind read at 2 probes" in field.describe()


def test_a_step_beyond_the_probes_reads_the_nearest_two_all_the_same() -> None:
    """The blend is the nearest two wherever the step is, and the pair is the two nearest."""
    field = ProbeField(
        probes=(
            WindProbe(latitude=START[1], longitude=START[2], samples=_wind(0.0, 10.0)),
            WindProbe(latitude=_north_of(6.0), longitude=START[2], samples=_wind(90.0, 10.0)),
        ),
        places=Places(CurrentSample(at=START_AT, set_deg=0.0, drift_knots=0.0)),
        held=HELD,
    )

    near = field.near(_north_of(5.0), START[2])

    assert len(near) == PROBE_BLEND
    assert near[0][0] < near[1][0]
    # A northerly and an easterly at equal weight blow towards the south-west, so the wind comes
    # from the north-east: neither reading alone, and not a jump from one to the other.
    halfway = field.at(_north_of(3.0), START[2], START_AT)
    assert halfway.wind_from_deg == pytest.approx(45.0, abs=0.01)
    # Averaged as velocities, two 10-knot readings at right angles are 7.07 knots, not 10: the
    # blend is the wind at the place, not the larger of the two numbers.
    assert halfway.wind_knots == pytest.approx(7.07, abs=0.01)


def test_five_probes_say_how_far_apart_they_are_and_what_model_they_are() -> None:
    """Provenance: the count, the spacing, the blend, the cell and the current, in one sentence."""
    field = ProbeField(
        probes=tuple(
            WindProbe(latitude=_north_of(nm), longitude=START[2], samples=_wind(0.0, 10.0))
            for nm in (0.0, 1.0, 2.0, 3.0, 4.0)
        ),
        places=Places(None),
        held=HELD,
        missing=2,
    )

    field.at(START[1], START[2], START_AT)
    sentence = field.describe()

    assert "wind read at 5 probes" in sentence
    assert "3 NM ahead" in sentence
    assert "30° either side" in sentence
    assert "6 NM dead ahead" in sentence
    assert "the 2 nearest, blended by distance" in sentence
    assert "HRRR's 3 km" in sentence
    assert "2 probe(s) could not be read" in sentence
    assert "the CO-OPS prediction stations within 20 nm" in sentence
    # No station reached the step: the gun's current is held there, and the sentence says so.
    assert "no station was within range at 1 point(s)" in sentence
    assert field.at(START[1], START[2], START_AT).current_drift_knots == HELD.current_drift_knots


def test_one_probe_is_one_reading_and_says_so() -> None:
    """A course with one mark has one probe, and nothing pretends otherwise."""
    field = ProbeField(
        probes=(WindProbe(latitude=START[1], longitude=START[2], samples=_wind(20.0, 8.0)),),
        places=Places(CurrentSample(at=START_AT, set_deg=90.0, drift_knots=0.0)),
        held=HELD,
    )

    assert field.at(_north_of(4.0), START[2], START_AT).wind_from_deg == 20.0
    assert "wind read at one probe" in field.describe()
    assert "blended by distance" not in field.describe()


def test_two_probes_that_cancel_answer_with_the_nearest_reading() -> None:
    """Two exactly opposite readings blend to no wind at all; a vector of zero is not a wind."""
    field = ProbeField(
        probes=(
            WindProbe(latitude=START[1], longitude=START[2], samples=_wind(0.0, 10.0)),
            WindProbe(latitude=START[1], longitude=START[2], samples=_wind(180.0, 10.0)),
        ),
        places=Places(CurrentSample(at=START_AT, set_deg=90.0, drift_knots=0.0)),
        held=HELD,
    )

    reading = field.at(START[1], START[2], START_AT)

    assert reading.wind_knots == 10.0
    assert reading.wind_from_deg in (0.0, 180.0)
