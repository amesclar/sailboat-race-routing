"""The 1 km depth grid, and the rule that turns it into a boat's shallow water (SCRUM-845).

`land_mask.py` keeps a route off a headland. It says nothing about water that is deep enough to
float a hull on the chart but not deep enough to float this one, and a shoal is as unswimable as a
rock. The boat already carries `draft_m`; this module supplies the missing side: a depth per cell,
and a decision that a cell is too shallow when its depth is below the draft times `DRAFT_FACTOR`.

**The grid is the recording's, not a survey.** It is built offline by
`scripts/build-depth-mask.py` from the NOAA ENC depth areas this repository records
(`app/data/chart/noaa-enc-sf-bay-depth.geojson`, SCRUM-658's source, DEPARE, public domain, MLLW),
one byte per 0.008333° cell over that recording's box: the shallowest depth bound any recorded area
gives for the cell, in decimetres, 0 where no depth area covers it. It is committed and pinned by
`DEPTH_SHA256`, so a copy that changes without this line changing fails its test.

**Three answers, and they are not two.** A position outside the box is not checked and the route
says how many samples it could not check; a cell inside the box with no depth area has *no answer*
and fails closed, because admitting it would be guessing; a cell with a depth is compared with the
draft. A depth area is a band (`DRVAL1`–`DRVAL2`), and the shallow bound is the only number safe to
route against: the water is at least that deep, and may be more.

**What it cannot catch.** The bands are the ENC compilation's, not a continuous surface; one cell is
about a kilometre, so a channel narrower than that is averaged away; the datum is chart datum
(MLLW), not the tide, so a rising tide can make a refused cell passable and a falling one the
reverse. The source and the threshold travel in every warning, so a reader is never told "checked"
and left to assume "deep enough".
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
# and no volume to have a depth check. `DEPTH_MASK_PATH` renames it for a deployment with its own.
DEPTH_PATH = Path(__file__).resolve().parent / "data" / "depth_1km_sf_bay.bin.z"

# The same cell and origin as the land grid (`land_mask.py`), so a depth cell and a land cell cover
# the same water. The box is the recording's own, snapped outward to whole cells.
CELL_DEG = 180.0 / 21_600  # 0.008333°, about 1 km
WEST = -122.55
SOUTH = 37.75
COLS = 30
ROWS = 18
NORTH = SOUTH + ROWS * CELL_DEG  # 37.90
EAST = WEST + COLS * CELL_DEG  # -122.30

# The boat is refused water shallower than three times its draft: one draft to float it and two to
# take the sea that is left — the swell, the heel, the tide against it and a metre of chart error.
DRAFT_FACTOR = 3.0

# The response says what the route was checked against, and the day this copy was taken.
DEPTH_SOURCE = "NOAA ENC Depth_Area (DEPARE), San Francisco Bay, 1 km cells"
DEPTH_RETRIEVED_AT = datetime(2026, 12, 8, tzinfo=UTC)
# The asset is committed, so its hash is the pin: a copy that changes without this line changing
# fails `tests/test_depth_mask.py` rather than shipping a grid nobody reviewed.
DEPTH_SHA256 = "55b04ba4c5493e1eb1c819b73863c7bdd038b97ac3189ae588a9491490e89d1c"


class DepthGrid(Protocol):
    """What the router needs from a depth source: what the boat needs, where, and what is there.

    A protocol rather than the class itself, because the router's tests check the detour against a
    rectangle of invented shallow water rather than the recorded bay.
    """

    @property
    def source(self) -> str:
        """Which grid this is, in the words a warning repeats."""
        ...

    @property
    def draft_m(self) -> float:
        """The boat's draft, in metres, as the warning repeats it."""
        ...

    @property
    def required_m(self) -> float:
        """The depth this boat needs, in metres: its draft times `DRAFT_FACTOR`."""
        ...

    def covers(self, latitude: float, longitude: float) -> bool:
        """Whether the grid has jurisdiction at this position."""
        ...

    def shallow(self, latitude: float, longitude: float) -> float | None:
        """The cell's shallowest recorded depth in metres, or `None` where it has no answer."""
        ...


@dataclass(frozen=True)
class DepthMask:
    """The unpacked grid: one byte per cell, decimetres, 0 for no depth area."""

    cells: bytes
    source: str = DEPTH_SOURCE
    retrieved_at: datetime = DEPTH_RETRIEVED_AT

    def _index(self, latitude: float, longitude: float) -> int | None:
        """The cell's place in the buffer, or `None` when the position is outside the box."""
        if not (WEST <= longitude < EAST and SOUTH <= latitude < NORTH):
            return None
        row = min(ROWS - 1, max(0, math.floor((NORTH - latitude) / CELL_DEG)))
        column = min(COLS - 1, max(0, math.floor((longitude - WEST) / CELL_DEG)))
        return row * COLS + column

    def covers(self, latitude: float, longitude: float) -> bool:
        """Whether the position is inside the recorded box."""
        return self._index(latitude, longitude) is not None

    def shallow(self, latitude: float, longitude: float) -> float | None:
        """The cell's shallowest recorded depth, or `None` inside the box where none is recorded.

        Outside the box the caller asks `covers` first; this answers `None` there too, because there
        is no depth to give either way.
        """
        index = self._index(latitude, longitude)
        if index is None:
            return None
        decimetres = self.cells[index]
        return None if decimetres == 0 else decimetres / 10.0


@dataclass(frozen=True)
class DepthLimit:
    """A mask with one boat's draft applied: the rule the router tests a cell against.

    The draft lives here rather than in the asset, so one mask serves every boat and a draft change
    needs no rebuild (SCRUM-845).
    """

    mask: DepthMask
    draft_m: float

    @property
    def source(self) -> str:
        return self.mask.source

    @property
    def required_m(self) -> float:
        """The depth this boat needs: its draft times `DRAFT_FACTOR`."""
        return self.draft_m * DRAFT_FACTOR

    def covers(self, latitude: float, longitude: float) -> bool:
        return self.mask.covers(latitude, longitude)

    def shallow(self, latitude: float, longitude: float) -> float | None:
        return self.mask.shallow(latitude, longitude)


def load(path: str | Path = DEPTH_PATH, *, draft_m: float | None = None) -> DepthLimit | None:
    """The grid at `path` with `draft_m` applied, or `None` when it cannot be used.

    `draft_m` is None for a boat whose dimensions were never recorded: there is no threshold to test
    against, so the caller gets no grid and the route says depth was not checked. A missing file, a
    body that is not zlib and a grid of the wrong size answer `None` for the same reason as the land
    grid: a service that refused every route over a corrupt asset would be worse than one that plans
    and says what it did not look at.
    """
    if draft_m is None or not math.isfinite(draft_m) or draft_m <= 0:
        return None
    mask = _unpack(str(path))
    return None if mask is None else DepthLimit(mask=mask, draft_m=draft_m)


@lru_cache(maxsize=4)
def _unpack(path: str) -> DepthMask | None:
    """The grid at `path`, or `None` when it cannot be read."""
    try:
        raw = zlib.decompress(Path(path).read_bytes())
    except (OSError, zlib.error):
        return None
    if len(raw) != ROWS * COLS:
        return None
    return DepthMask(cells=raw)


def available(path: str | Path = DEPTH_PATH) -> bool:
    """Whether a grid can be read, for `/health` to name without asking a route to find out."""
    return _unpack(str(path)) is not None


def clear_cache() -> None:
    """Drop the grids `load` remembers. The tests use it; a process never needs to."""
    _unpack.cache_clear()
