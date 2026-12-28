"""The 1 km depth grid: its pin, its recorded boxes, and the draft rule applied to it.

SCRUM-845 built it over San Francisco Bay; SCRUM-880 added the reference race's water, so the two
are one asset and the tests below are about both.
"""

from __future__ import annotations

import hashlib
import json
import zlib
from datetime import UTC
from pathlib import Path
from typing import Any
from xml.etree import ElementTree

import pytest

from app import depth_mask
from app.depth_mask import (
    CELL_DEG,
    DEPTH_SHA256,
    DEPTH_SOURCE,
    DepthBox,
    DepthLimit,
    DepthMask,
)

ROOT = Path(__file__).resolve().parent.parent

# A synthetic two-box asset: the first box is one row of two cells, the second one cell.
HEADER: dict[str, Any] = {
    "boxes": [
        {"name": "First", "west": 0.0, "south": 0.0, "cols": 2, "rows": 1, "offset": 0},
        {"name": "Second", "west": 1.0, "south": 1.0, "cols": 1, "rows": 1, "offset": 2},
    ],
    "cell_deg": CELL_DEG,
    "retrieved": "2026-12-08",
    "source": "a test recording",
}


def centre(box: DepthBox, column: int, row: int) -> tuple[float, float]:
    """The latitude and longitude at the middle of one of `box`'s cells."""
    latitude = box.south + (box.rows - row - 0.5) * CELL_DEG
    longitude = box.west + (column + 0.5) * CELL_DEG
    return latitude, longitude


def asset(tmp_path: Path, body: bytes, **changes: object) -> Path:
    """A grid file holding `HEADER` (with `changes`) and `body`, cleared of the reader's cache."""
    path = tmp_path / "grid.bin.z"
    header = {**HEADER, **changes}
    path.write_bytes(zlib.compress(json.dumps(header).encode() + b"\n" + body))
    depth_mask.clear_cache()
    return path


def test_the_bundled_grid_is_the_recordings_rebuild() -> None:
    """The asset is committed, so its hash is the pin: a copy that changes is a reviewed change."""
    packed = (ROOT / "app/data/depth_1km.bin.z").read_bytes()

    assert hashlib.sha256(packed).hexdigest() == DEPTH_SHA256
    mask = depth_mask.read()
    assert mask is not None
    assert len(mask.cells) == sum(box.cols * box.rows for box in mask.boxes)


def test_the_grid_holds_the_reference_races_water_and_the_bay() -> None:
    """Four recordings: the bay, the San Juans, Whidbey and the BYC water (SCRUM-1369)."""

    mask = depth_mask.read()
    assert mask is not None

    assert [box.name for box in mask.boxes] == [
        "San Francisco Bay",
        "San Juan Islands",
        "Admiralty Inlet and Puget Sound",
        "Bellingham Bay to Point Roberts",
    ]
    # The central bay, south of Alcatraz, and the strait south of the San Juans.
    assert mask.covers(37.85, -122.45)
    assert mask.covers(48.40, -122.75)
    assert mask.shallow(37.85, -122.45) is not None
    assert mask.shallow(37.85, -122.45) != pytest.approx(0.0)
    assert (mask.shallow(48.40, -122.75) or 0.0) > 2.13
    # The reference race is sailed round the San Juans; the box holds Orcas and Friday Harbor.
    box = mask.box_at(48.60, -122.90)
    assert box is not None
    assert box.name == "San Juan Islands"

    # The Round Whidbey course is sailed on Admiralty Inlet and Puget Sound (SCRUM-914).
    whidbey = mask.box_at(48.20, -122.75)
    assert whidbey is not None
    assert whidbey.name == "Admiralty Inlet and Puget Sound"
    assert whidbey.retrieved is not None
    assert whidbey.retrieved.isoformat() == "2026-12-09"
    assert (mask.shallow(48.20, -122.75) or 0.0) > 10.0

    # The BYC courses are sailed on Bellingham Bay to Point Roberts (SCRUM-1369).
    byc = mask.box_at(48.95158, -122.9871)
    assert byc is not None
    assert byc.name == "Bellingham Bay to Point Roberts"
    assert byc.retrieved is not None
    assert byc.retrieved.isoformat() == "2026-12-28"
    assert mask.shallow(48.95158, -122.9871) is not None


def test_every_round_whidbey_and_byc_mark_has_a_depth_box() -> None:
    """SCRUM-1369: depth is checked inside the Round Whidbey and BYC boxes."""
    mask = depth_mask.read()
    assert mask is not None
    root = ROOT.parents[1]
    courses = sorted((root / "fixtures/data/courses/round-whidbey-2026").glob("*.gpx"))
    courses += sorted((root / "fixtures/data/courses/byc-long-distance-2026").glob("*.gpx"))
    assert len(courses) == 14
    namespace = {"g": "http://www.topografix.com/GPX/1/1"}
    for course in courses:
        for point in ElementTree.parse(course).getroot().findall(".//g:rtept", namespace):
            latitude = float(point.get("lat", ""))
            longitude = float(point.get("lon", ""))
            assert mask.covers(latitude, longitude), f"{course.name}: {latitude}, {longitude}"
            if course.name.startswith("round-whidbey"):
                assert mask.shallow(latitude, longitude) is not None, (
                    f"{course.name}: {latitude}, {longitude}"
                )


def test_the_grid_has_no_jurisdiction_outside_every_box() -> None:
    """A degree from either recording, the grid says so instead of inventing a depth."""
    mask = depth_mask.read()
    assert mask is not None

    # Between the two boxes, and south of the San Juans.
    assert not mask.covers(44.0, -122.5)
    assert mask.shallow(44.0, -122.5) is None
    assert mask.box_at(44.0, -122.5) is None

    box = mask.boxes[0]
    # The corners of a box are inside it; a cell past either edge is not.
    assert mask.covers(box.south, box.west)
    assert not mask.covers(box.north, box.west)
    assert not mask.covers(box.south, box.east)


def test_the_boxes_of_one_asset_are_found_by_their_own_places() -> None:
    """The second box's cells start where the first ends, so a position finds its own byte."""
    mask = DepthMask(
        cells=b"\x0a\x14\x1e",
        boxes=tuple(
            DepthBox(
                name=str(entry["name"]),
                west=entry["west"],
                south=entry["south"],
                cols=entry["cols"],
                rows=entry["rows"],
                offset=entry["offset"],
            )
            for entry in HEADER["boxes"]
        ),
    )

    first, second = mask.boxes
    assert mask.shallow(*centre(first, 0, 0)) == pytest.approx(1.0)
    assert mask.shallow(*centre(first, 1, 0)) == pytest.approx(2.0)
    assert mask.shallow(*centre(second, 0, 0)) == pytest.approx(3.0)
    assert mask.box_at(*centre(second, 0, 0)) == second
    # The gap between the boxes belongs to neither.
    assert not mask.covers(0.5, 0.5)
    assert mask.box_at(0.5, 0.5) is None


def test_a_cell_with_no_depth_area_has_no_answer() -> None:
    """Inside a box a zero byte is "not recorded", never "deep": it is not a number to compare."""
    box = DepthBox(name="Bay", west=0.0, south=0.0, cols=2, rows=2, offset=0)
    mask = DepthMask(cells=bytes([37, 0, 0, 0]), boxes=(box,))

    assert mask.shallow(*centre(box, 0, 0)) == pytest.approx(3.7)
    assert mask.shallow(*centre(box, 1, 1)) is None


def test_the_mask_holds_depths_and_the_draft_is_applied_afterwards() -> None:
    """One mask serves every boat: a shallower draft lowers the need, and nothing is rebuilt."""
    box = DepthBox(name="Bay", west=0.0, south=0.0, cols=2, rows=2, offset=0)
    mask = DepthMask(cells=bytes(50 for _ in range(4)), boxes=(box,))

    deep = DepthLimit(mask=mask, draft_m=2.13)
    shallow = DepthLimit(mask=mask, draft_m=1.5)

    assert deep.required_m == pytest.approx(6.39)
    assert shallow.required_m == pytest.approx(4.5)
    assert deep.source == DEPTH_SOURCE
    assert deep.shallow(*centre(box, 0, 0)) == pytest.approx(5.0)
    assert deep.covers(*centre(box, 0, 0)) is True


def test_a_boat_with_no_draft_gets_no_grid_to_compare_against() -> None:
    """No draft on file is no threshold, so the route is told depth was not checked."""
    assert depth_mask.load(draft_m=None) is None
    assert depth_mask.load(draft_m=0.0) is None
    assert depth_mask.load(draft_m=float("nan")) is None


def test_an_unreadable_grid_is_none_rather_than_a_refusal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A corrupt asset costs the route its depth check and never takes the service down."""
    missing = tmp_path / "gone.bin.z"
    assert depth_mask.load(missing, draft_m=2.0) is None
    assert depth_mask.available(missing) is False

    not_zlib = tmp_path / "corrupt.bin.z"
    not_zlib.write_bytes(b"not a zlib body")
    assert depth_mask.load(not_zlib, draft_m=2.0) is None

    no_header = tmp_path / "headerless.bin.z"
    no_header.write_bytes(zlib.compress(b"\x01\x02"))
    assert depth_mask.read(no_header) is None

    bad_json = tmp_path / "bad-json.bin.z"
    bad_json.write_bytes(zlib.compress(b"{not json\n\x01"))
    assert depth_mask.read(bad_json) is None

    no_boxes = tmp_path / "no-boxes.bin.z"
    no_boxes.write_bytes(zlib.compress(json.dumps({"source": "x"}).encode() + b"\n\x01"))
    assert depth_mask.read(no_boxes) is None

    # A box that cannot be read as one: no numbers, no size, a size that is not the body's.
    assert depth_mask.read(asset(tmp_path, b"\x01\x02", boxes="two")) is None
    assert depth_mask.read(asset(tmp_path, b"\x01\x02", retrieved="the day before")) is None
    broken = [{"name": "First", "west": 0.0, "south": 0.0, "cols": "wide", "rows": 1, "offset": 0}]
    assert depth_mask.read(asset(tmp_path, b"\x01", boxes=broken)) is None
    assert depth_mask.read(asset(tmp_path, b"", boxes=[])) is None
    short = [{"name": "First", "west": 0.0, "south": 0.0, "cols": 2, "rows": 1, "offset": 0}]
    assert depth_mask.read(asset(tmp_path, b"\x01", boxes=short)) is None
    # Offsets are the asset's own arithmetic: a box that starts anywhere else is not trusted.
    gap = [
        {"name": "First", "west": 0.0, "south": 0.0, "cols": 1, "rows": 1, "offset": 0},
        {"name": "Second", "west": 1.0, "south": 1.0, "cols": 1, "rows": 1, "offset": 2},
    ]
    assert depth_mask.read(asset(tmp_path, b"\x01\x02\x03", boxes=gap)) is None
    empty = [{"name": "First", "west": 0.0, "south": 0.0, "cols": 0, "rows": 1, "offset": 0}]
    assert depth_mask.read(asset(tmp_path, b"\x01", boxes=empty)) is None

    # A grid of the right size with no depth area still loads: it has an answer, "nothing recorded".
    empty_grid = tmp_path / "empty.bin.z"
    empty_grid.write_bytes(zlib.compress(json.dumps(HEADER).encode() + b"\n" + bytes(3)))
    assert depth_mask.load(empty_grid, draft_m=2.0) is not None

    monkeypatch.setenv("DEPTH_MASK_PATH", str(missing))
    depth_mask.clear_cache()


def test_the_box_is_whole_land_grid_cells() -> None:
    """A depth cell and a land cell cover the same water, so neither answers about half a cell."""
    box = DepthBox(name="Bay", west=-122.55, south=37.75, cols=30, rows=18, offset=0)

    assert pytest.approx(box.west + box.cols * CELL_DEG) == box.east
    assert pytest.approx(box.south + box.rows * CELL_DEG) == box.north
    assert pytest.approx(180.0 / 21_600) == CELL_DEG
    assert box.locate(box.north, box.west) is None
    assert box.locate(box.south, box.east) is None
    assert box.locate(box.south, box.west) == box.offset + (box.rows - 1) * box.cols


def test_the_asset_source_names_every_recording_it_holds() -> None:
    """A reader is told what the depth came from, not only that it was below the draft."""
    mask = depth_mask.read()
    assert mask is not None

    assert "NOAA ENC" in mask.source
    assert "San Francisco Bay" in mask.source
    assert "San Juan Islands" in mask.source
    assert "Bellingham Bay to Point Roberts" in mask.source
    assert mask.retrieved_at.tzinfo == UTC


def test_a_grid_built_from_a_recording_keeps_that_recording_s_day(tmp_path: Path) -> None:
    """A rebuilt asset carries its own day and source, not this module's constants."""
    path = asset(tmp_path, b"\x01\x02\x03")
    mask = depth_mask.read(path)

    assert mask is not None
    assert mask.source == "a test recording"
    assert mask.retrieved_at.year == 2026
    assert depth_mask.available(path) is True


def one_box(
    tmp_path: Path, name: str, *, west: float = 2.0, south: float = 2.0, cells: bytes = b"\x0c"
) -> Path:
    """A one-cell asset named `name`, cleared of the reader's cache."""
    header = {
        "boxes": [{"name": name, "west": west, "south": south, "cols": 1, "rows": 1, "offset": 0}],
        "cell_deg": CELL_DEG,
        "retrieved": "2026-12-10",
        "source": DEPTH_SOURCE,
    }
    path = tmp_path / f"{name}.bin.z"
    path.write_bytes(zlib.compress(json.dumps(header).encode() + b"\n" + cells))
    depth_mask.clear_cache()
    return path


def test_two_assets_merge_into_one_grid(tmp_path: Path) -> None:
    """A recorded box is a second asset whose cells follow the committed ones (SCRUM-917)."""
    first = depth_mask.read(asset(tmp_path, b"\x0a\x0b\x00"))
    third = depth_mask.read(one_box(tmp_path, "Third"))
    assert first is not None and third is not None

    mask = depth_mask.merge([first, third])

    assert mask is not None
    assert [box.name for box in mask.boxes] == ["First", "Second", "Third"]
    assert [box.offset for box in mask.boxes] == [0, 2, 3]
    assert mask.cells == b"\x0a\x0b\x00\x0c"
    assert mask.shallow(2.0 + 0.5 * CELL_DEG, 2.0 + 0.5 * CELL_DEG) == pytest.approx(1.2)


def test_a_box_two_assets_hold_is_kept_once(tmp_path: Path) -> None:
    """The committed asset wins a corner, so a promoted recording does not appear twice."""
    first = depth_mask.read(asset(tmp_path, b"\x0a\x0b\x00"))
    same = depth_mask.read(one_box(tmp_path, "Again", west=0.0, south=0.0))
    assert first is not None and same is not None

    mask = depth_mask.merge([first, same])

    assert mask is not None
    assert [box.name for box in mask.boxes] == ["First", "Second"]
    assert mask.cells == b"\x0a\x0b\x00"


def test_no_boxes_at_all_is_no_grid(tmp_path: Path) -> None:
    """An empty overlay alone is the answer "nothing recorded", which the page shows as such."""
    assert depth_mask.merge([]) is None
    assert depth_mask.read_all(tmp_path / "gone.bin.z", tmp_path / "no-overlay") is None
    assert depth_mask.available_all(tmp_path / "gone.bin.z") is False
    empty = tmp_path / "empty-overlay"
    empty.mkdir()
    assert depth_mask.read_all(tmp_path / "gone.bin.z", empty) is None


def test_the_overlay_is_read_beside_the_committed_grid(tmp_path: Path) -> None:
    """Every readable box joins the grid; one that cannot be read costs only itself."""
    overlay = tmp_path / "overlay"
    overlay.mkdir()
    (overlay / "box.bin.z").write_bytes(one_box(tmp_path, "Third").read_bytes())
    (overlay / "broken.bin.z").write_bytes(b"not zlib")
    depth_mask.clear_cache()

    mask = depth_mask.read_all(depth_mask.DEPTH_PATH, overlay)

    assert mask is not None
    assert "Third" in [box.name for box in mask.boxes]
    assert len(mask.boxes) == 5
    assert depth_mask.available_all(depth_mask.DEPTH_PATH, overlay) is True
    assert depth_mask.load_all(depth_mask.DEPTH_PATH, overlay, draft_m=None) is None
    assert depth_mask.load_all(depth_mask.DEPTH_PATH, overlay, draft_m=2.0) is not None


def test_a_directory_that_cannot_be_listed_holds_no_boxes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A directory the process cannot read is an empty overlay, not a failed page."""

    def refuse(self: Path, _pattern: str) -> list[Path]:
        raise PermissionError("not yours")

    depth_mask.clear_cache()
    monkeypatch.setattr(Path, "glob", refuse)

    assert depth_mask.read_overlay(tmp_path) == ()
    depth_mask.clear_cache()
