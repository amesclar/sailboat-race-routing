"""The grid build itself: the shapes a NOAA answer can take, and the cell each one fills.

The committed asset's pin is `test_depth_mask.py`; these tests are about the code a recording job
runs on a fetched box — the parts a handful of real extracts do not exercise.
"""

from __future__ import annotations

import gzip
import json
import zlib
from pathlib import Path
from typing import Any

import pytest

from app import depth_grid


def recording(
    path: Path, features: list[dict[str, Any]], *, cols: int = 2, rows: int = 2
) -> depth_grid.Recording:
    """A one-box recording over `0, 0` holding `features`."""
    path.write_text(json.dumps({"type": "FeatureCollection", "features": features}))
    return depth_grid.Recording(
        name="Test box",
        path=path,
        west=0.0,
        south=0.0,
        cols=cols,
        rows=rows,
        retrieved="2026-12-10",
    )


def feature(geometry: dict[str, Any], shallow: float | None) -> dict[str, Any]:
    return {
        "type": "Feature",
        "properties": {"DRVAL1": shallow, "DRVAL2": 30.0},
        "geometry": geometry,
    }


def square(west: float, south: float, east: float, north: float) -> list[list[float]]:
    return [[west, south], [east, south], [east, north], [west, north], [west, south]]


def test_a_multipart_area_fills_every_cell_it_covers(tmp_path: Path) -> None:
    """A MultiPolygon is read ring by ring; its second polygon is not dropped on the floor."""
    geometry = {
        "type": "MultiPolygon",
        "coordinates": [
            [square(-0.1, -0.1, 0.05, 0.1)],
            [square(0.05, -0.1, 0.1, 0.1)],
        ],
    }

    cells = depth_grid.cells_of(recording(tmp_path / "multi.geojson", [feature(geometry, 4.0)]))

    assert cells == bytes([40] * 4)


def test_a_large_area_is_filed_once_however_often_it_is_added(tmp_path: Path) -> None:
    """A polygon spanning many buckets is tested every time, and filed once."""
    big = square(-0.5, -0.5, 0.5, 0.5)

    cells = depth_grid.cells_of(
        recording(
            tmp_path / "big.geojson",
            [feature({"type": "Polygon", "coordinates": [big]}, 6.0)] * 2,
        )
    )

    assert cells == bytes([60] * 4)


def test_a_small_area_is_filed_under_the_bucket_that_holds_it(tmp_path: Path) -> None:
    """A shoal inside one bucket is found from that bucket: a sample tests the few areas near it."""
    cells = depth_grid.cells_of(
        recording(
            tmp_path / "small.geojson",
            [
                feature(
                    {"type": "Polygon", "coordinates": [square(-0.001, -0.001, 0.018, 0.018)]},
                    2.5,
                )
            ],
        )
    )

    assert cells == bytes([25] * 4)


def test_an_area_with_no_shallow_bound_is_skipped(tmp_path: Path) -> None:
    """A band without `DRVAL1` says nothing safe about the water, so it fills no cell."""
    cells = depth_grid.cells_of(
        recording(
            tmp_path / "none.geojson",
            [feature({"type": "Polygon", "coordinates": [square(-0.1, -0.1, 0.1, 0.1)]}, None)],
        )
    )

    assert cells == bytes(4)


def test_a_box_is_snapped_outward_to_whole_cells() -> None:
    """The grid's box holds every fetched area, and a one-cell box is still a box."""
    box = depth_grid.box_for(0.001, 0.001, 0.002, 0.002)

    assert box.west <= 0.001
    assert box.south <= 0.001
    assert box.east >= 0.002
    assert box.north >= 0.002
    assert box.cols == 1
    assert box.rows == 1


def test_a_negative_bound_is_a_drying_area_at_one_decimetre(tmp_path: Path) -> None:
    """Water above chart datum is as shallow as a byte can say, not zero: zero means no answer."""
    cells = depth_grid.cells_of(
        recording(
            tmp_path / "drying.geojson",
            [feature({"type": "Polygon", "coordinates": [square(-0.1, -0.1, 0.1, 0.1)]}, -1.2)],
        )
    )

    assert cells == bytes([1] * 4)


def test_the_asset_names_every_box_and_its_day(tmp_path: Path) -> None:
    """One asset over several recordings carries each box's own corners and day."""
    first = recording(tmp_path / "first.geojson", [], cols=1, rows=1)
    second = depth_grid.Recording(
        name="Second box",
        path=tmp_path / "first.geojson",
        west=1.0,
        south=1.0,
        cols=1,
        rows=1,
        retrieved="2026-12-11",
    )

    header, _, cells = zlib.decompress(depth_grid.build([first, second])).partition(b"\n")
    document = json.loads(header)

    assert [box["name"] for box in document["boxes"]] == ["Test box", "Second box"]
    assert [box["offset"] for box in document["boxes"]] == [0, 1]
    assert document["retrieved"] == "2026-12-11"
    assert len(cells) == 2


@pytest.mark.parametrize("suffix", [".geojson", ".geojson.gz"])
def test_a_recording_is_read_plain_or_gzipped(tmp_path: Path, suffix: str) -> None:
    """The committed extracts come both ways, so a recording job's file is read the same."""
    path = tmp_path / f"box{suffix}"
    body = json.dumps({"type": "FeatureCollection", "features": []}).encode()
    path.write_bytes(gzip.compress(body) if suffix.endswith(".gz") else body)
    held = depth_grid.Recording("Box", path, 0.0, 0.0, 1, 1, "2026-12-10")

    assert depth_grid.read_recording(held) == {"type": "FeatureCollection", "features": []}
