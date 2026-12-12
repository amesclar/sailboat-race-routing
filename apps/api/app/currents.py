"""The current by place: the recorded prediction stations and the depth bin a boat reads.

SCRUM-958. The planner blended the two nearest stations at the course's first mark and held that
one vector over the whole line, so Deception Pass, Wasp Passage and Cattle Pass were given the same
water. This module holds the other half of the answer: **which stations exist, where they are, and
which of their published depth bins a boat's draft reads.**

The table is recorded, not fetched: `data/currents/stations.json` is the CO-OPS station metadata as
it answered on the day it carries, so an offline stack, a test and a deployed image all blend the
same stations. A station publishes its current at many depths; a keel boat is in the water its
draft sits in, so `Station.bin_for` picks the published bin nearest the draft and the shallowest
one when no draft is on file. Nothing here fetches, blends or samples: `app/weather.py` owns the
policy of how far a station reaches and how two are combined.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path

# The copy bundled with the image: `app/data/` travels with `app/`, so a deployment needs no
# download and no volume to know which stations it may blend.
STATIONS_PATH = Path(__file__).resolve().parent / "data" / "currents" / "stations.json"


@dataclass(frozen=True)
class Bin:
    """One published measurement depth at a station: its number in the CO-OPS request, and depth."""

    number: int
    depth_m: float


@dataclass(frozen=True)
class Station:
    """A prediction station: where it is, and the depths it publishes a current at."""

    id: str
    name: str
    latitude: float
    longitude: float
    bins: tuple[Bin, ...]

    def bin_for(self, draft_m: float | None) -> Bin:
        """The published bin nearest a boat's draft, or the shallowest when no draft is on file.

        A keel sits at its draft, so the nearest published depth is the water it is in. The
        shallowest bin is the honest default for a conditions readout that carries no boat: it is
        the water a small keel is in, and never a depth the station does not publish.
        """
        if draft_m is None:
            return min(self.bins, key=lambda bin: (bin.depth_m, bin.number))
        return min(self.bins, key=lambda bin: (abs(bin.depth_m - draft_m), bin.number))


@dataclass(frozen=True)
class Table:
    """The recorded station table, with the day it was read and the licence it carries."""

    source: str
    licence: str
    retrieved_at: datetime
    stations: tuple[Station, ...]

    def station(self, station_id: str) -> Station:
        """One station by id; an id the table does not hold is refused rather than guessed."""
        for station in self.stations:
            if station.id == station_id:
                return station
        known = ", ".join(station.id for station in self.stations)
        raise ValueError(f"{station_id} is not a recorded current station; the table holds {known}")


def _object(value: object, what: str) -> dict[str, object]:
    """A JSON object, or a refusal naming what was not one."""
    if not isinstance(value, dict):
        raise ValueError(f"{what} is not an object")
    return {str(key): item for key, item in value.items()}


def _text(value: object, what: str) -> str:
    """A JSON string, or a refusal naming what was not one."""
    if not isinstance(value, str) or not value:
        raise ValueError(f"{what} is not text: {value}")
    return value


def _number(value: object, what: str) -> float:
    """A JSON number, or a refusal naming what was not one."""
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise ValueError(f"{what} is not a number: {value}")
    return float(value)


def _station(value: object, where: Path) -> Station:
    """One station from the table, with its bins in order or a refusal naming the file."""
    entry = _object(value, f"a station in {where}")
    station_id = _text(entry.get("id"), f"the id of a station in {where}")
    raw_bins = entry.get("bins")
    if not isinstance(raw_bins, list) or not raw_bins:
        raise ValueError(f"{where}: station {station_id} publishes no depth bins")
    bins: list[Bin] = []
    for raw in raw_bins:
        pair = raw if isinstance(raw, list) and len(raw) == 2 else None
        if pair is None:
            raise ValueError(f"{where}: a bin of station {station_id} is not a pair")
        number = _number(pair[0], f"a bin number of {station_id}")
        depth = _number(pair[1], f"a bin depth of {station_id}")
        if depth <= 0:
            raise ValueError(f"{where}: station {station_id} publishes a depth of {depth} m")
        bins.append(Bin(number=int(number), depth_m=depth))
    return Station(
        id=station_id,
        name=_text(entry.get("name"), f"the name of {station_id}"),
        latitude=_number(entry.get("latitude"), f"the latitude of {station_id}"),
        longitude=_number(entry.get("longitude"), f"the longitude of {station_id}"),
        bins=tuple(sorted(bins, key=lambda bin: bin.number)),
    )


@lru_cache(maxsize=4)
def load(path: str | None = None) -> Table:
    """The recorded station table, refused by name when the file is not one.

    Cached: the table is committed, so reading it once per process is enough, and a test that
    points at another file gets that file's own entry.
    """
    file = Path(path) if path is not None else STATIONS_PATH
    try:
        document = json.loads(file.read_text())
    except FileNotFoundError as error:
        raise ValueError(f"no current station table at {file}") from error
    except json.JSONDecodeError as error:
        raise ValueError(f"{file} is not JSON: {error}") from error
    body = _object(document, f"{file}")
    raw_stations = body.get("stations")
    if not isinstance(raw_stations, list) or not raw_stations:
        raise ValueError(f"{file} names no stations")
    retrieved = _text(body.get("retrieved_at"), f"the day {file} was read")
    try:
        retrieved_at = datetime.strptime(retrieved, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)
    except ValueError as error:
        raise ValueError(f"{file}: {retrieved} is not a UTC timestamp") from error
    return Table(
        source=_text(body.get("source"), f"the source of {file}"),
        licence=_text(body.get("licence"), f"the licence of {file}"),
        retrieved_at=retrieved_at,
        stations=tuple(_station(entry, file) for entry in raw_stations),
    )
