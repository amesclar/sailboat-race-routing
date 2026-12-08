#!/usr/bin/env python3
"""Build the 1 km depth grid from the recorded NOAA ENC depth areas (SCRUM-845).

Reads `apps/api/app/data/depth/noaa-enc-sf-bay-depth.geojson` and writes
`apps/api/app/data/depth_1km_sf_bay.bin.z`: one byte per 0.008333° cell over the recording's box,
holding the shallowest depth bound any recorded depth area gives for that cell.

The build is offline on purpose: it reads the recording the image ships, so a rebuild needs no
network and no raster library. The grid is aligned to the land grid's cells (`land_mask.py`), so the
two masks answer about the same square metre.

Usage:
    python3 scripts/build-depth-mask.py            # write the asset and print its pin
    python3 scripts/build-depth-mask.py --check    # compare the asset with a rebuild, write nothing
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RECORDING = ROOT / "apps/api/app/data/depth/noaa-enc-sf-bay-depth.geojson"
ASSET = ROOT / "apps/api/app/data/depth_1km_sf_bay.bin.z"

# The same cell the land grid uses (180° / 21,600 rows), so a depth cell and a land cell cover the
# same water. The box is the recording's own, snapped outward to whole cells.
CELL_DEG = 180.0 / 21_600
WEST = -122.55
SOUTH = 37.75
COLS = 30
ROWS = 18

# How many sample points of a cell must be tested: the centre and the four quarter points, so a
# narrow shoal that only clips a corner is still recorded. A cell keeps the shallowest answer.
SAMPLES = (0.5, 0.25, 0.75)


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


def build(recording: Path) -> bytes:
    """The packed grid: one byte per cell, 0 for no area, else the shallow bound in decimetres."""
    document = json.loads(recording.read_text())
    areas: list[tuple[list, float]] = []
    for feature in document["features"]:
        bound = feature["properties"]["DRVAL1"]
        if bound is None:
            continue
        areas.append(([(ring, bbox(ring)) for ring in rings(feature["geometry"])], float(bound)))

    cells = bytearray(ROWS * COLS)
    for row in range(ROWS):
        for column in range(COLS):
            shallowest: float | None = None
            for latitude_step in SAMPLES:
                latitude = SOUTH + (ROWS - row - 1 + latitude_step) * CELL_DEG
                for longitude_step in SAMPLES:
                    longitude = WEST + (column + longitude_step) * CELL_DEG
                    depth = depth_at(areas, longitude, latitude)
                    if depth is not None and (shallowest is None or depth < shallowest):
                        shallowest = depth
            if shallowest is not None:
                # Drying heights are negative: the cell is at or above chart datum, which is as
                # shallow as a byte can say.
                cells[row * COLS + column] = max(1, min(250, math.ceil(shallowest * 10)))
    return zlib.compress(bytes(cells), 9)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="compare, write nothing")
    arguments = parser.parse_args()
    packed = build(RECORDING)
    if arguments.check:
        current = ASSET.read_bytes()
        if current != packed:
            print(f"{ASSET.name} is not the recording's rebuild; run this script", file=sys.stderr)
            return 1
        print(f"{ASSET.name} is the recording's rebuild")
        return 0
    ASSET.write_bytes(packed)
    print(f"wrote {ASSET.relative_to(ROOT)} ({len(packed)} bytes)")
    print(f"sha256 {hashlib.sha256(packed).hexdigest()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
