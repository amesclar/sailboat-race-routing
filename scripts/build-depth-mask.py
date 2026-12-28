#!/usr/bin/env python3
"""Build the 1 km depth grid from the recorded NOAA ENC depth areas (SCRUM-845, SCRUM-880, SCRUM-917).

Reads every recording listed in `RECORDINGS` — `apps/api/app/data/depth/` — and writes
`apps/api/app/data/depth_1km.bin.z`: a JSON header naming the boxes, a newline, then one byte per
0.008333° cell, holding the shallowest depth bound any recorded depth area gives for that cell.

The grid itself is `app/depth_grid.py`, which the page's recording job calls too: this script is the
list of committed recordings and the pin, not a second copy of the build. The build is offline on
purpose: it reads the recordings the image ships, so a rebuild needs no network and no raster
library.

Usage:
    python3 scripts/build-depth-mask.py            # write the asset and print its pin
    python3 scripts/build-depth-mask.py --check    # compare the asset with a rebuild, write nothing
"""

from __future__ import annotations

import argparse
import hashlib
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIRECTORY = ROOT / "apps/api/app/data/depth"
ASSET = ROOT / "apps/api/app/data/depth_1km.bin.z"

# The grid code is the app's, so the recording job and this script build the same cells.
sys.path.insert(0, str(ROOT / "apps/api"))

from app.depth_grid import Recording, build  # noqa: E402

RECORDINGS = (
    Recording(
        name="San Francisco Bay",
        path=DIRECTORY / "noaa-enc-sf-bay-depth.geojson",
        west=-122.55,
        south=37.75,
        cols=30,
        rows=18,
        retrieved="2026-12-08",
    ),
    Recording(
        name="San Juan Islands",
        path=DIRECTORY / "noaa-enc-san-juan-islands-depth.geojson.gz",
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
        path=DIRECTORY / "noaa-enc-admiralty-inlet-depth.geojson.gz",
        west=-122.85,
        south=47.85,
        cols=66,
        rows=72,
        retrieved="2026-12-09",
    ),
    # The water the BYC long-distance courses are sailed on (SCRUM-1369): Bellingham Bay to Point
    # Roberts, 72 x 58 cells over `-123.05, 48.525, -122.45, 49.008333`.
    Recording(
        name="Bellingham Bay to Point Roberts",
        path=DIRECTORY / "noaa-enc-byc-bellingham-bay-depth.geojson.gz",
        west=-123.05,
        south=48.525,
        cols=72,
        rows=58,
        retrieved="2026-12-28",
    ),
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="compare, write nothing")
    arguments = parser.parse_args()
    packed = build(RECORDINGS)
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
