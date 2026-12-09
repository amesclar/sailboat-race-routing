#!/usr/bin/env python3
"""Build the 1 km depth grid from the recorded NOAA ENC depth areas (SCRUM-845, SCRUM-880).

Reads every recording listed in `RECORDINGS` — `apps/api/app/data/depth/` — and writes
`apps/api/app/data/depth_1km.bin.z`: a JSON header naming the boxes, a newline, then one byte per
0.008333° cell, holding the shallowest depth bound any recorded depth area gives for that cell.

The build is offline on purpose: it reads the recordings the image ships, so a rebuild needs no
network and no raster library. The grid is aligned to the land grid's cells (`land_mask.py`), so the
two masks answer about the same square metre.

Usage:
    python3 scripts/build-depth-mask.py            # write the asset and print its pin
    python3 scripts/build-depth-mask.py --check    # compare the asset with a rebuild, write nothing
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import math
import sys
import zlib
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIRECTORY = ROOT / "apps/api/app/data/depth"
ASSET = ROOT / "apps/api/app/data/depth_1km.bin.z"

# The same cell the land grid uses (180° / 21,600 rows), so a depth cell and a land cell cover the
# same water. The box is the recording's own, snapped outward to whole cells.
CELL_DEG = 180.0 / 21_600
# What every warning repeats, and the boxes it names after it.
SOURCE = "NOAA ENC Depth_Area (DEPARE), 1 km cells, MLLW"

# How many sample points of a cell must be tested: the centre and the four quarter points, so a
# narrow shoal that only clips a corner is still recorded. A cell keeps the shallowest answer.
SAMPLES = (0.5, 0.25, 0.75)

# The bucket a polygon is filed under, in degrees, so a sample is tested against the few areas near
# it rather than all of them. A polygon covering more than `BIG_CELLS` buckets is always tested.
BUCKET_DEG = 0.02
BIG_CELLS = 4


@dataclass(frozen=True)
class Recording:
    """One recorded water: its file, the box it is built over, the name a warning uses, its day."""

    name: str
    file: str
    west: float
    south: float
    cols: int
    rows: int
    retrieved: str


RECORDINGS = (
    Recording(
        name="San Francisco Bay",
        file="noaa-enc-sf-bay-depth.geojson",
        west=-122.55,
        south=37.75,
        cols=30,
        rows=18,
        retrieved="2026-12-08",
    ),
    Recording(
        name="San Juan Islands",
        file="noaa-enc-san-juan-islands-depth.geojson.gz",
        west=-123.20,
        south=48.35,
        cols=78,
        rows=60,
        retrieved="2026-12-08",
    ),
    # The water the Round Whidbey course is sailed on (SCRUM-914): Admiralty Inlet and Puget Sound,
    # 66 x 72 cells over `-122.85, 47.85, -122.30, 48.45`.
    Recording(
        name="Admiralty Inlet and Puget Sound",
        file="noaa-enc-admiralty-inlet-depth.geojson.gz",
        west=-122.85,
        south=47.85,
        cols=66,
        rows=72,
        retrieved="2026-12-09",
    ),
)


def read_recording(recording: Recording) -> dict:
    """The GeoJSON document of a recording, plain or gzipped."""
    path = DIRECTORY / recording.file
    body = path.read_bytes()
    if path.suffix == ".gz":
        body = gzip.decompress(body)
    return json.loads(body)


def rings(geometry: dict) -> list[list[tuple[float, float]]]:
    """Every ring of a Polygon or MultiPolygon, as longitude/latitude pairs."""
    if geometry["type"] == "Polygon":
        return [[(float(x), float(y)) for x, y in ring] for ring in geometry["coordinates"]]
    return [
        [(float(x), float(y)) for x, y in ring]
        for polygon in geometry["coordinates"]
        for ring in polygon
    ]


def bbox(ring: list[tuple[float, float]]) -> tuple[float, float, float, float]:
    """The ring's west, south, east and north edges."""
    xs = [point[0] for point in ring]
    ys = [point[1] for point in ring]
    return min(xs), min(ys), max(xs), max(ys)


def inside(ring: list[tuple[float, float]], longitude: float, latitude: float) -> bool:
    """Whether a point is inside the ring, by the even-odd rule."""
    found = False
    for index in range(len(ring)):
        x1, y1 = ring[index]
        x2, y2 = ring[(index + 1) % len(ring)]
        if (y1 > latitude) != (y2 > latitude):
            crossing = x1 + (latitude - y1) * (x2 - x1) / (y2 - y1)
            if longitude < crossing:
                found = not found
    return found


class Index:
    """The recorded areas, filed by bucket so a sample tests the few polygons that could cover it."""

    def __init__(self) -> None:
        self.buckets: dict[tuple[int, int], list[tuple[list, float]]] = {}
        self.big: list[tuple[list, float]] = []

    def add(self, area: tuple[list, float]) -> None:
        """File an area under every bucket its rings' boxes touch, or under `big` when they span many."""
        for _ring, box in area[0]:
            low_x = math.floor(box[0] / BUCKET_DEG)
            high_x = math.floor(box[2] / BUCKET_DEG)
            low_y = math.floor(box[1] / BUCKET_DEG)
            high_y = math.floor(box[3] / BUCKET_DEG)
            if (high_x - low_x + 1) * (high_y - low_y + 1) > BIG_CELLS:
                if area not in self.big:
                    self.big.append(area)
                return
            for x in range(low_x, high_x + 1):
                for y in range(low_y, high_y + 1):
                    self.buckets.setdefault((x, y), []).append(area)

    def near(self, longitude: float, latitude: float) -> list[tuple[list, float]]:
        """The areas that could cover a point."""
        return self.buckets.get((math.floor(longitude / BUCKET_DEG), math.floor(latitude / BUCKET_DEG)), []) + self.big


def depth_at(areas: list[tuple[list, float]], longitude: float, latitude: float) -> float | None:
    """The shallowest bound of any area covering a point, or `None` when none does.

    Every ring of an area is tested with the even-odd rule, so a hole in a shallow area (deeper
    water inside it) is honoured rather than filled.
    """
    shallowest: float | None = None
    for rings_of_area, bound in areas:
        hit = False
        for ring, box in rings_of_area:
            if box[0] <= longitude <= box[2] and box[1] <= latitude <= box[3] and inside(
                ring, longitude, latitude
            ):
                hit = not hit
        if hit and (shallowest is None or bound < shallowest):
            shallowest = bound
    return shallowest


def cells_of(recording: Recording) -> bytes:
    """The recording's cells: 0 for no area, else the shallow bound in decimetres."""
    document = read_recording(recording)
    index = Index()
    for feature in document["features"]:
        bound = feature["properties"]["DRVAL1"]
        if bound is None:
            continue
        index.add(([(ring, bbox(ring)) for ring in rings(feature["geometry"])], float(bound)))

    cells = bytearray(recording.rows * recording.cols)
    for row in range(recording.rows):
        for column in range(recording.cols):
            shallowest: float | None = None
            for latitude_step in SAMPLES:
                latitude = recording.south + (recording.rows - row - 1 + latitude_step) * CELL_DEG
                for longitude_step in SAMPLES:
                    longitude = recording.west + (column + longitude_step) * CELL_DEG
                    depth = depth_at(index.near(longitude, latitude), longitude, latitude)
                    if depth is not None and (shallowest is None or depth < shallowest):
                        shallowest = depth
            if shallowest is not None:
                # Drying heights are negative: the cell is at or above chart datum, which is as
                # shallow as a byte can say.
                cells[row * recording.cols + column] = max(1, min(250, math.ceil(shallowest * 10)))
    return bytes(cells)


def build() -> bytes:
    """The packed asset: a header naming every box, a newline, then the cells in order."""
    boxes = []
    offset = 0
    body = bytearray()
    for recording in RECORDINGS:
        boxes.append(
            {
                "name": recording.name,
                "west": round(recording.west, 6),
                "south": round(recording.south, 6),
                "cols": recording.cols,
                "rows": recording.rows,
                "offset": offset,
                "retrieved": recording.retrieved,
            }
        )
        cells = cells_of(recording)
        body.extend(cells)
        offset += len(cells)

    header = {
        "boxes": boxes,
        "cell_deg": CELL_DEG,
        # The newest day any box was fetched: a reader that wants one day for the asset gets that
        # one, and each box carries its own beside it.
        "retrieved": max(recording.retrieved for recording in RECORDINGS),
        "source": f"{SOURCE}: {', '.join(recording.name for recording in RECORDINGS)}",
    }
    line = json.dumps(header, sort_keys=True, separators=(",", ":")).encode()
    return zlib.compress(line + b"\n" + bytes(body), 9)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="compare, write nothing")
    arguments = parser.parse_args()
    packed = build()
    if arguments.check:
        current = ASSET.read_bytes()
        if current != packed:
            print(f"{ASSET.name} is not the recordings' rebuild; run this script", file=sys.stderr)
            return 1
        print(f"{ASSET.name} is the recordings' rebuild")
        return 0
    ASSET.write_bytes(packed)
    print(f"wrote {ASSET.relative_to(ROOT)} ({len(packed)} bytes)")
    print(f"sha256 {hashlib.sha256(packed).hexdigest()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
