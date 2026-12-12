"""The answers themselves: the wind, current, waves, tide and conditions a reader gets, and the
series they are sampled from (SCRUM-996)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

from app.evaluate import Conditions as PlanConditions
from app.weather_records import (
    ConditionsError,
    CurrentSample,
    Provenance,
    Station,
    TideSample,
    WaveSample,
    WindSample,
    _current_at,
    _from_vector,
    _nearest,
    _vector,
    _wind_at,
)


@dataclass(frozen=True)
class Wind:
    """A wind series with its provenance."""

    provenance: Provenance
    samples: tuple[WindSample, ...]


@dataclass(frozen=True)
class Current:
    """A current series, blended across stations, with the stations named.

    `places` is the same stations kept as a field, so a plan can ask for the current at each point
    it sails rather than at the one the series was fetched for (SCRUM-958).
    """

    provenance: Provenance
    samples: tuple[CurrentSample, ...]
    stations: tuple[str, ...]
    places: PlaceCurrent | None = None


@dataclass(frozen=True)
class PlaceCurrent:
    """The stations a course can reach, and the current they give at any place and moment.

    SCRUM-958. `samples` on a `Current` is one point's series; this is the field behind it: each
    station the course comes near, its own series, and a blend weighted by distance for whichever
    point is asked. A point no station reaches answers `None`, so the caller can say so rather than
    hold a vector from somewhere else.
    """

    places: tuple[tuple[Station, tuple[CurrentSample, ...]], ...]
    radius_nm: float

    def near(
        self, latitude: float, longitude: float
    ) -> tuple[tuple[float, Station, tuple[CurrentSample, ...]], ...]:
        """The stations within the radius of this place, nearest first, each with its distance."""
        ranked = sorted(
            (
                (_nearest(station, latitude, longitude), station, samples)
                for station, samples in self.places
            ),
            key=lambda pair: pair[0],
        )
        return tuple(pair for pair in ranked if pair[0] <= self.radius_nm)

    def at(self, latitude: float, longitude: float, moment: datetime) -> CurrentSample | None:
        """The distance-weighted blend of the nearest stations, or `None` outside them all."""
        near = self.near(latitude, longitude)
        if not near:
            return None
        east = north = weight_total = 0.0
        for distance, _, samples in near:
            sample = _current_at(samples, moment)
            weight = 1.0 / max(distance, 0.1)
            sample_east, sample_north = _vector(sample)
            east += sample_east * weight
            north += sample_north * weight
            weight_total += weight
        return _from_vector(east / weight_total, north / weight_total, moment)

    def describe(self) -> str:
        """What the blend covers, in the words a plan carries about its current."""
        return (
            f"current: the CO-OPS prediction stations within {self.radius_nm:g} nm of each point, "
            "blended as vectors at the hour the boat is there, each at the bin nearest the boat's "
            "draft"
        )


@dataclass(frozen=True)
class Waves:
    """A wave series, shown for reference and never used to plan."""

    provenance: Provenance
    samples: tuple[WaveSample, ...]


@dataclass(frozen=True)
class Tide:
    """A predicted water-level series at one station."""

    station: Station
    datum: str
    samples: tuple[TideSample, ...]
    provenance: Provenance


@dataclass(frozen=True)
class Conditions:
    """Everything one request asked for, with every reason not to trust it."""

    latitude: float
    longitude: float
    start: datetime
    end: datetime
    wind: Wind
    current: Current
    tide: Tide | None
    waves: Waves | None
    warnings: tuple[str, ...]


@dataclass(frozen=True)
class ConditionsSeries:
    """The fetched wind and current series a plan walks, sampled at each leg's start time.

    A plan used to be walked on one reading for the whole course. Read leg by leg instead, the
    series is sampled where the boat actually is, so a forecast that builds or backs between marks
    shows up in the schedule rather than being averaged away at the gun.
    """

    wind: tuple[WindSample, ...]
    current: tuple[CurrentSample, ...]

    def covers(self, moment: datetime) -> bool:
        """Whether a moment is inside both series, where reading it is interpolation, not a hold."""
        return (
            self.wind[0].at <= moment <= self.wind[-1].at
            and self.current[0].at <= moment <= self.current[-1].at
        )

    def at(self, moment: datetime) -> PlanConditions:
        """The wind and current at a moment, read the way the sources themselves are read."""
        wind = _wind_at(self.wind, moment)
        current = _current_at(self.current, moment)
        return PlanConditions(
            wind_from_deg=wind.from_deg,
            wind_knots=wind.knots,
            current_set_deg=current.set_deg,
            current_drift_knots=current.drift_knots,
        )


def conditions_series(
    wind: Sequence[WindSample], current: Sequence[CurrentSample]
) -> ConditionsSeries:
    """Order a posted series so its ends are its earliest and latest hours.

    These samples arrive from a client rather than from a parser, so they are sorted here rather
    than trusted: `covers` reads the first and last element to decide whether an hour is inside.
    """
    if not wind or not current:
        raise ConditionsError("a conditions series needs at least one wind and one current sample")
    samples: list[WindSample | CurrentSample] = [*wind, *current]
    for sample in samples:
        if sample.at.tzinfo is None:
            raise ConditionsError("series times must carry a timezone; times are compared in UTC")
    return ConditionsSeries(
        wind=tuple(sorted(wind, key=lambda sample: sample.at)),
        current=tuple(sorted(current, key=lambda sample: sample.at)),
    )
