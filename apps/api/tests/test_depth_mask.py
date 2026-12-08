"""The 1 km depth grid: its pin, its sampling, and the draft rule applied to it (SCRUM-845)."""

from __future__ import annotations

import hashlib
import zlib
from datetime import UTC
from pathlib import Path

import pytest

from app import depth_mask
from app.depth_mask import (
    CELL_DEG,
    COLS,
    DEPTH_SHA256,
    DEPTH_SOURCE,
    DRAFT_FACTOR,
    EAST,
    NORTH,
    ROWS,
    SOUTH,
    WEST,
    DepthLimit,
    DepthMask,
)

ROOT = Path(__file__).resolve().parent.parent


def test_the_bundled_grid_is_the_recording_s_rebuild() -> None:
    """The asset is committed, so its hash is the pin: a copy that changes is a reviewed change."""
    packed = (ROOT / "app/data/depth_1km_sf_bay.bin.z").read_bytes()

    assert hashlib.sha256(packed).hexdigest() == DEPTH_SHA256
    assert len(zlib.decompress(packed)) == ROWS * COLS


def test_the_bundled_grid_answers_over_the_recorded_bay() -> None:
    """The middle of the bay has a depth, so the grid is not an all-zero file."""
    grid = depth_mask.load(draft_m=2.13)

    assert grid is not None
    assert grid.required_m == pytest.approx(2.13 * DRAFT_FACTOR)
    # The central bay, south of Alcatraz: recorded water, deeper than a yacht's draft.
    assert grid.covers(37.85, -122.45)
    depth = grid.shallow(37.85, -122.45)
    assert depth is not None
    assert depth > 2.13


def test_the_grid_has_no_jurisdiction_outside_its_box() -> None:
    """Puget Sound is outside the recording, and the grid says so instead of inventing a depth."""
    grid = depth_mask.load(draft_m=2.13)
    assert grid is not None

    assert not grid.covers(48.0, -122.0)
    assert grid.shallow(48.0, -122.0) is None

    # The corners of the box are inside it; a degree east is not.
    assert grid.covers(SOUTH, WEST)
    assert not grid.covers(NORTH, WEST)
    assert not grid.covers(SOUTH, EAST)


def test_a_cell_with_no_depth_area_has_no_answer() -> None:
    """Inside the box a zero byte is "not recorded", never "deep": it is not a number to compare."""
    cells = bytearray(ROWS * COLS)
    cells[0] = 37  # 3.7 m, the north-west cell
    mask = DepthMask(cells=bytes(cells))

    assert mask.shallow(NORTH - CELL_DEG / 2, WEST + CELL_DEG / 2) == pytest.approx(3.7)
    assert mask.shallow(NORTH - 3 * CELL_DEG, WEST + CELL_DEG / 2) is None


def test_the_mask_holds_depths_and_the_draft_is_applied_afterwards() -> None:
    """One mask serves every boat: a shallower draft lowers the need, and nothing is rebuilt."""
    cells = bytes(50 for _ in range(ROWS * COLS))  # 5.0 m everywhere
    mask = DepthMask(cells=cells)

    deep = DepthLimit(mask=mask, draft_m=2.13)
    shallow = DepthLimit(mask=mask, draft_m=1.5)

    assert deep.required_m == pytest.approx(6.39)
    assert shallow.required_m == pytest.approx(4.5)
    assert deep.source == DEPTH_SOURCE
    assert deep.shallow(37.85, -122.45) == pytest.approx(5.0)
    assert deep.covers(37.85, -122.45) is True


def test_a_boat_with_no_draft_gets_no_grid_to_compare_against() -> None:
    """No draft on file is no threshold, so the route is told depth was not checked."""
    assert depth_mask.load(draft_m=None) is None
    assert depth_mask.load(draft_m=0.0) is None
    assert depth_mask.load(draft_m=float("nan")) is None


def test_an_unreadable_grid_is_none_rather_than_a_refusal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A corrupt asset costs the route its depth check and never takes the service down."""
    depth_mask.clear_cache()
    missing = tmp_path / "gone.bin.z"
    assert depth_mask.load(missing, draft_m=2.0) is None
    assert depth_mask.available(missing) is False

    not_zlib = tmp_path / "corrupt.bin.z"
    not_zlib.write_bytes(b"not a zlib body")
    assert depth_mask.load(not_zlib, draft_m=2.0) is None

    wrong_size = tmp_path / "short.bin.z"
    wrong_size.write_bytes(zlib.compress(b"\x01" * 10))
    assert depth_mask.load(wrong_size, draft_m=2.0) is None

    # A grid of the right size with no depth area still loads: it has an answer, "nothing recorded".
    empty = tmp_path / "empty.bin.z"
    empty.write_bytes(zlib.compress(bytes(ROWS * COLS)))
    assert depth_mask.load(empty, draft_m=2.0) is not None
    monkeypatch.setenv("DEPTH_MASK_PATH", str(tmp_path / "gone.bin.z"))
    depth_mask.clear_cache()


def test_the_box_is_whole_land_grid_cells() -> None:
    """A depth cell and a land cell cover the same water, so neither answers about half a cell."""
    assert pytest.approx(WEST + COLS * CELL_DEG) == EAST
    assert pytest.approx(SOUTH + ROWS * CELL_DEG) == NORTH
    assert pytest.approx(180.0 / 21_600) == CELL_DEG


def test_the_response_source_names_the_recording_and_its_day() -> None:
    """A reader is told what the depth came from, not only that it was below the draft."""
    grid = depth_mask.load(draft_m=2.0)
    assert grid is not None
    assert "NOAA ENC" in grid.source
    assert grid.mask.retrieved_at == depth_mask.DEPTH_RETRIEVED_AT
    assert grid.mask.retrieved_at.tzinfo == UTC
