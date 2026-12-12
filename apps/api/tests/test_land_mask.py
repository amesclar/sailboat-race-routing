"""The bundled land grid: the asset, its pin, and the cells a known place falls in.

The two positions are the only real geography in this suite, on purpose: one mountain that is
certainly land and one stretch of the Pacific that is certainly not, which is enough to prove the
reader indexes the grid the way the format says.
"""

from __future__ import annotations

import hashlib
import zlib
from pathlib import Path

from app import land_mask

ASSET = Path(__file__).resolve().parents[1] / "app" / "data" / "land_mask_1km.bin.z"
MOUNT_RAINIER = (46.85, -121.76)
OPEN_PACIFIC = (47.60, -126.50)


def test_the_asset_is_the_copy_the_module_pins() -> None:
    """The checksum is the pin: a grid that changes without it fails here, not on the water."""
    assert hashlib.sha256(ASSET.read_bytes()).hexdigest() == land_mask.MASK_SHA256


def test_the_asset_decompresses_to_the_grid_the_module_names() -> None:
    """One bit per cell of 21,600 x 43,200 is 116,640,000 bytes, and a shorter grid is refused."""
    assert len(zlib.decompress(ASSET.read_bytes())) == land_mask.MASK_BYTES


def test_a_mountain_is_land_and_the_open_pacific_is_not() -> None:
    """The reader indexes rows from the north pole and columns from 180 W, as the format says."""
    mask = land_mask.load()
    assert mask is not None
    assert mask.is_land(*MOUNT_RAINIER) is True
    assert mask.is_land(*OPEN_PACIFIC) is False


def test_the_grid_carries_the_provenance_a_response_has_to_name() -> None:
    """A finding says which grid called a cell land, so the grid names itself and its day."""
    mask = land_mask.load()
    assert mask is not None
    assert mask.source.startswith("GLOBE v1.0")
    assert "doi:10.7289/V52R3PMS" in mask.source
    assert mask.retrieved_at.tzinfo is not None


def test_a_missing_asset_is_no_mask_rather_than_clear_water(tmp_path: Path) -> None:
    """A grid that is not there answers nothing, and the check turns that into a warning."""
    assert land_mask.load(tmp_path / "gone.bin.z") is None
    assert land_mask.available(tmp_path / "gone.bin.z") is False


def test_a_body_that_is_not_zlib_is_refused(tmp_path: Path) -> None:
    """A truncated download is a fault, not a mask: it must not read as water everywhere."""
    path = tmp_path / "not-a-mask.bin.z"
    path.write_bytes(b"this is not compressed")
    assert land_mask.load(path) is None


def test_a_grid_of_the_wrong_size_is_refused(tmp_path: Path) -> None:
    """A grid of the right shape is required, because only the shape makes the indexing safe."""
    path = tmp_path / "short.bin.z"
    path.write_bytes(zlib.compress(b"\x00" * 8))
    assert land_mask.load(path) is None


def test_the_loaded_grid_can_be_dropped() -> None:
    """The tests load other assets; production loads one and keeps it."""
    land_mask.load()
    land_mask.clear_cache()
    assert land_mask.load() is not None
