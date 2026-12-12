"""The GLOBE 1 km land grid, and what it is worth to a route (SCRUM-694).

The planner ships no chart data: `CONSTRAINTS_PATH` names an operator's polygon file, and with it
unset `constraints.py` could only warn that land was not checked. This module adds the one coarse
land check that needs no operator — the NOAA/NCEI GLOBE v1.0 land/sea grid, one bit per 0.008333°
cell (about 1 km at the equator) — by reading wind-map's derived asset rather than building a second
one.

**It fails closed, unlike wind-map's copy.** There the mask only decides whether a wave arrow is
drawn, so an unreadable asset quietly answers "not land". Here a mask hit blocks a route and a miss
is read as clear water, so an unreadable asset answers *nothing*: `load()` returns `None`, and the
constraint check turns that into the same `land_not_checked` warning it had before.

**One kilometre is a coarse interim, not a chart.** A breakwater, a rock, a moored pontoon and a
drying shoal are all smaller than one cell, and a cell that touches the shore counts as land, so a
route brushing a coastline can be called a crossing. That is why the finding names the grid that
made it instead of saying "land", and why SCRUM-658's OSM seamark and NOAA ENC adapters are still
the answer for anything a boat can hit.

Provenance: GLOBE v1.0 is not subject to U.S. copyright and NOAA/NCEI asks for the citation
doi:10.7289/V52R3PMS. The asset is wind-map's derived copy (blob `f00102cf`, one bit per cell,
1 = land, row-major from 90 N / 180 W, the low bit of each byte first, zlib level 9);
`app/data/README.md` carries its checksum and the rebuild pointer.
"""

from __future__ import annotations

import math
import zlib
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path
from typing import Protocol

# The copy bundled with the image: `app/data/` travels with `app/`, so an image needs no download
# and no volume to have a land check. `LAND_MASK_PATH` renames it for a deployment with its own.
MASK_PATH = Path(__file__).resolve().parent / "data" / "land_mask_1km.bin.z"
MASK_ROWS = 21_600
MASK_COLS = 43_200
MASK_BYTES = MASK_ROWS * MASK_COLS // 8  # 116,640,000, about 123 MB of RSS to inflate
MASK_CELL_DEG = 180.0 / MASK_ROWS  # 0.008333°, about 1 km
MASK_LAT_TOP = 90.0
MASK_LON_LEFT = -180.0

# What the response says the route was checked against. A grid and a chart age differently, so both
# the name and the day this copy was taken travel with the finding.
MASK_SOURCE = "GLOBE v1.0 1 km land/sea grid (NOAA/NCEI, doi:10.7289/V52R3PMS)"
MASK_RETRIEVED_AT = datetime(2026, 12, 6, tzinfo=UTC)
# The asset is committed, so its hash is the pin: a copy that changes without this line changing
# fails `tests/test_land_mask.py` rather than shipping a grid nobody reviewed.
MASK_SHA256 = "da17af4ad07b27107af3a77841ccf298b4420826651d0c201f0221265777b16f"


class LandGrid(Protocol):
    """What the route check needs from a land source: its provenance and a point test.

    A protocol rather than the class itself, because the tests check the sampling against a
    rectangle of invented land instead of inflating 116 MB to ask about one island.
    """

    @property
    def source(self) -> str:
        """Which grid this is, in the words a finding repeats."""
        ...

    @property
    def retrieved_at(self) -> datetime:
        """The day this copy was taken, because a grid and a chart age differently."""
        ...

    def is_land(self, latitude: float, longitude: float) -> bool:
        """Whether the cell containing the position is land."""
        ...


@dataclass(frozen=True)
class LandMask:
    """The unpacked grid: one bit per cell, 1 = land, with the provenance a response carries."""

    bits: bytes
    source: str = MASK_SOURCE
    retrieved_at: datetime = MASK_RETRIEVED_AT

    def is_land(self, latitude: float, longitude: float) -> bool:
        """Whether the cell containing the position is land.

        A position outside the world is clamped rather than refused: `constraints.py` has already
        refused one by the time a route reaches here, and a grid lookup cannot invent a coastline.
        """
        row = min(MASK_ROWS - 1, max(0, math.floor((MASK_LAT_TOP - latitude) / MASK_CELL_DEG)))
        column = min(MASK_COLS - 1, max(0, math.floor((longitude - MASK_LON_LEFT) / MASK_CELL_DEG)))
        index = row * MASK_COLS + column
        return bool((self.bits[index >> 3] >> (index & 7)) & 1)


@lru_cache(maxsize=4)
def load(path: str | Path = MASK_PATH) -> LandMask | None:
    """The grid at `path`, or `None` when it cannot be used.

    A missing file, a body that is not zlib and a grid of the wrong size all answer `None` rather
    than raising: the caller's job is to say in a warning that land was not checked, and a service
    that refused every route because an asset was corrupt would be a worse answer than one that
    plans and says what it did not look at.
    """
    try:
        raw = zlib.decompress(Path(path).read_bytes())
    except (OSError, zlib.error):
        return None
    if len(raw) != MASK_BYTES:
        return None
    return LandMask(bits=raw)


def available(path: str | Path = MASK_PATH) -> bool:
    """Whether a grid can be read, for `/health` to name without asking a route to find out."""
    return load(path) is not None


def clear_cache() -> None:
    """Drop the grids `load` remembers. The tests use it; a process never needs to."""
    load.cache_clear()
