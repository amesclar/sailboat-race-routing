"""The 1 km depth grid, and the rule that turns it into a boat's shallow water.

Built for one bay (SCRUM-845) and extended to the reference race's water (SCRUM-880).

`land_mask.py` keeps a route off a headland. It says nothing about water that is deep enough to
float a hull on the chart but not deep enough to float this one, and a shoal is as unswimable as a
rock. The boat already carries `draft_m`; this module supplies the missing side: a depth per cell,
and a decision that a cell is too shallow when its depth is below the draft times `DRAFT_FACTOR`.

**The grid is the recordings', not a survey.** It is built offline by
`scripts/build-depth-mask.py` from the NOAA ENC depth areas this repository records in
`app/data/depth/` (DEPARE, public domain, MLLW), one byte per 0.008333° cell. One asset holds
several recorded boxes — San Francisco Bay, and the San Juan Islands the reference race is sailed
in — because a crew plans in whichever water they race in, and a file per venue would make the
loader guess which one applies. Each byte is the shallowest depth bound any recorded area gives for
that cell, in decimetres, 0 where no depth area covers it. The asset is committed and pinned by
`DEPTH_SHA256`, so a copy that changes without this line changing fails its test.

**Three answers, and they are not two.** A position outside every box is not checked and the route
says how many samples it could not check; a cell inside a box with no depth area has *no answer* and
fails closed, because admitting it would be guessing; a cell with a depth is compared with the
draft. A depth area is a band (`DRVAL1`–`DRVAL2`), and the shallow bound is the only number safe to
route against: the water is at least that deep, and may be more.

**What it cannot catch.** The bands are the ENC compilation's, not a continuous surface; one cell is
about a kilometre, so a channel narrower than that is averaged away; the datum is chart datum
(MLLW), not the tide, so a rising tide can make a refused cell passable and a falling one the
reverse. The source and the threshold travel in every warning, so a reader is never told "checked"
and left to assume "deep enough".
"""

from __future__ import annotations

import json
import math
import zlib
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, date, datetime
from functools import lru_cache
from pathlib import Path
from typing import Protocol

# The copy bundled with the image: `app/data/` travels with `app/`, so an image needs no download
# and no volume to have a depth check. `DEPTH_MASK_PATH` renames it for a deployment with its own.
DEPTH_PATH = Path(__file__).resolve().parent / "data" / "depth_1km.bin.z"

# The same cell as the land grid (`land_mask.py`), so a depth cell and a land cell cover the same
# water. Each box is the recording's own, snapped outward to whole cells.
CELL_DEG = 180.0 / 21_600  # 0.008333°, about 1 km

# The boat is refused water shallower than three times its draft: one draft to float it and two to
# take the sea that is left — the swell, the heel, the tide against it and a metre of chart error.
DRAFT_FACTOR = 3.0

# The base of the words a warning repeats; a built grid carries its own line, naming its boxes.
DEPTH_SOURCE = "NOAA ENC Depth_Area (DEPARE), 1 km cells, MLLW"
# The newest day a bundled recording was fetched (UTC). Each box carries its own day beside it.
DEPTH_RETRIEVED_AT = datetime(2026, 12, 28, tzinfo=UTC)
# The asset is committed, so its hash is the pin: a copy that changes without this line changing
# fails `tests/test_depth_mask.py` rather than shipping a grid nobody reviewed.
DEPTH_SHA256 = "403f21a3666366b16ef29316e92ea8224e3a0e208c6d2041684196b49ef3b4de"


class Coverage(Protocol):
    """What a coverage question needs: whether a position lies inside a recorded box."""

    def covers(self, latitude: float, longitude: float) -> bool: ...


class DepthGrid(Protocol):
    """What the router needs from a depth source: what the boat needs, where, and what is there.

    A protocol rather than the class itself, because the router's tests check the detour against a
    rectangle of invented shallow water rather than the recorded water.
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
class DepthBox:
    """One recorded box: its south-west corner, its size in cells, and where its cells start."""

    name: str
    west: float
    south: float
    cols: int
    rows: int
    offset: int
    # The day this box's recording was fetched (SCRUM-914). A grid built before the field existed
    # carries none, and the asset's own day stands for it.
    retrieved: date | None = None

    @property
    def east(self) -> float:
        return self.west + self.cols * CELL_DEG

    @property
    def north(self) -> float:
        return self.south + self.rows * CELL_DEG

    def locate(self, latitude: float, longitude: float) -> int | None:
        """The cell's place in the buffer, or `None` when the position is outside this box."""
        if not (self.west <= longitude < self.east and self.south <= latitude < self.north):
            return None
        row = min(self.rows - 1, max(0, math.floor((self.north - latitude) / CELL_DEG)))
        column = min(self.cols - 1, max(0, math.floor((longitude - self.west) / CELL_DEG)))
        return self.offset + row * self.cols + column


@dataclass(frozen=True)
class DepthMask:
    """The unpacked grid: one byte per cell over every recorded box, decimetres, 0 for no area."""

    cells: bytes
    boxes: tuple[DepthBox, ...]
    source: str = DEPTH_SOURCE
    retrieved_at: datetime = DEPTH_RETRIEVED_AT

    def _index(self, latitude: float, longitude: float) -> int | None:
        """The cell's place in the buffer, or `None` when no recorded box holds the position."""
        for box in self.boxes:
            index = box.locate(latitude, longitude)
            if index is not None:
                return index
        return None

    def box_at(self, latitude: float, longitude: float) -> DepthBox | None:
        """The box that holds the position, for a reader that asks which water was checked."""
        for box in self.boxes:
            if box.locate(latitude, longitude) is not None:
                return box
        return None

    def covers(self, latitude: float, longitude: float) -> bool:
        """Whether the position is inside any recorded box."""
        return self._index(latitude, longitude) is not None

    def shallow(self, latitude: float, longitude: float) -> float | None:
        """The cell's shallowest recorded depth, or `None` inside a box where none is recorded.

        Outside every box the caller asks `covers` first; this answers `None` there too, because
        there is no depth to give either way.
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
    mask = read(path)
    return None if mask is None else DepthLimit(mask=mask, draft_m=draft_m)


def read(path: str | Path = DEPTH_PATH) -> DepthMask | None:
    """The grid at `path` with no boat applied, or `None` when it cannot be read.

    The route that answers "is my course recorded?" needs the boxes and the source and no draft, so
    this is the one reader both the router and that route go through.
    """
    return _unpack(str(path))


@lru_cache(maxsize=4)
def _unpack(path: str) -> DepthMask | None:
    """The grid at `path`, or `None` when it cannot be read.

    The body is a JSON header, a newline, then the cells: the header carries the boxes, so a
    recording added to the asset needs no constant here and no second code path.
    """
    try:
        raw = zlib.decompress(Path(path).read_bytes())
    except (OSError, zlib.error):
        return None
    header, separator, cells = raw.partition(b"\n")
    if not separator:
        return None
    try:
        document = json.loads(header)
        boxes = tuple(
            DepthBox(
                name=str(entry["name"]),
                west=float(entry["west"]),
                south=float(entry["south"]),
                cols=int(entry["cols"]),
                rows=int(entry["rows"]),
                offset=int(entry["offset"]),
                retrieved=(
                    date.fromisoformat(str(entry["retrieved"])) if entry.get("retrieved") else None
                ),
            )
            for entry in document["boxes"]
        )
        source = str(document["source"])
        retrieved = datetime.fromisoformat(str(document["retrieved"])).replace(tzinfo=UTC)
    except (KeyError, TypeError, ValueError):
        return None
    expected_offset = 0
    for box in boxes:
        if box.cols <= 0 or box.rows <= 0 or box.offset != expected_offset:
            return None
        expected_offset += box.cols * box.rows
    if not boxes or expected_offset != len(cells):
        return None
    return DepthMask(cells=cells, boxes=boxes, source=source, retrieved_at=retrieved)


def available(path: str | Path = DEPTH_PATH) -> bool:
    """Whether a grid can be read, for `/health` to name without asking a route to find out."""
    return _unpack(str(path)) is not None


def merge(masks: Iterable[DepthMask]) -> DepthMask | None:
    """One grid from several: every box in turn, with the cells joined and the offsets renumbered.

    A box already held by an earlier grid at the same corner is skipped, so a course box that was
    later committed to the asset does not appear twice and does not shadow its own cells.
    """
    boxes: list[DepthBox] = []
    cells = bytearray()
    source = DEPTH_SOURCE
    retrieved = DEPTH_RETRIEVED_AT
    for mask in masks:
        source = mask.source
        retrieved = max(retrieved, mask.retrieved_at)
        for box in mask.boxes:
            if any(
                abs(box.west - held.west) < CELL_DEG / 2
                and abs(box.south - held.south) < CELL_DEG / 2
                for held in boxes
            ):
                continue
            boxes.append(
                DepthBox(
                    name=box.name,
                    west=box.west,
                    south=box.south,
                    cols=box.cols,
                    rows=box.rows,
                    offset=len(cells),
                    retrieved=box.retrieved,
                )
            )
            cells.extend(mask.cells[box.offset : box.offset + box.cols * box.rows])
    if not boxes:
        return None
    names = ", ".join(box.name for box in boxes)
    return DepthMask(
        cells=bytes(cells),
        boxes=tuple(boxes),
        source=f"{DEPTH_SOURCE}: {names}" if DEPTH_SOURCE in source else source,
        retrieved_at=retrieved,
    )


def read_overlay(directory: str | Path) -> tuple[DepthMask, ...]:
    """Every recorded course box in `directory`, one file each (SCRUM-917).

    The directory is named by `DEPTH_OVERLAY_DIR`. A file that cannot be read is left out rather
    than taking the committed grid with it: a bad overlay must not cost a crew the checked water.
    """
    return _overlay(_overlay_signature(str(directory)))


def _overlay_signature(directory: str) -> tuple[str, tuple[str, ...]]:
    """What the overlay holds now: its files and their sizes, so a new box is a new cache entry."""
    try:
        entries = sorted(
            f"{path.name}:{path.stat().st_size}" for path in Path(directory).glob("*.bin.z")
        )
    except OSError:
        entries = []
    return directory, tuple(entries)


@lru_cache(maxsize=4)
def _overlay(signature: tuple[str, tuple[str, ...]]) -> tuple[DepthMask, ...]:
    """The overlay grids for one signature, unpacked once."""
    directory = Path(signature[0])
    masks: list[DepthMask] = []
    for entry in signature[1]:
        mask = _unpack(str(directory / entry.rsplit(":", 1)[0]))
        if mask is not None:
            masks.append(mask)
    return tuple(masks)


def read_all(path: str | Path = DEPTH_PATH, overlay: str | Path | None = None) -> DepthMask | None:
    """The committed grid and every recorded course box, as one grid (SCRUM-917).

    `overlay` is `DEPTH_OVERLAY_DIR`, or `None` for a deployment that keeps no recording. The
    committed asset wins a corner both hold, so its cells and its pin stay what a test checks.
    """
    masks: list[DepthMask] = []
    main = read(path)
    if main is not None:
        masks.append(main)
    if overlay:
        masks.extend(read_overlay(overlay))
    if not masks:
        return None
    return masks[0] if len(masks) == 1 else merge(masks)


def load_all(
    path: str | Path = DEPTH_PATH,
    overlay: str | Path | None = None,
    *,
    draft_m: float | None = None,
) -> DepthLimit | None:
    """The committed grid and the recorded boxes, with one boat's draft applied (SCRUM-917)."""
    if draft_m is None or not math.isfinite(draft_m) or draft_m <= 0:
        return None
    mask = read_all(path, overlay)
    return None if mask is None else DepthLimit(mask=mask, draft_m=draft_m)


def available_all(path: str | Path = DEPTH_PATH, overlay: str | Path | None = None) -> bool:
    """Whether any grid can be read, committed or recorded, for `/health`."""
    return read_all(path, overlay) is not None


def clear_cache() -> None:
    """Drop the grids `read` and `read_overlay` remember. The tests and a new box use it."""
    _unpack.cache_clear()
    _overlay.cache_clear()
