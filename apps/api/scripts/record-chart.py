#!/usr/bin/env python3
"""Record the NOAA ENC harbour extract for a raced box, or for every box (SCRUM-957).

The recorder is a person's decision and a commit: it asks the ENC Direct to GIS service for the
depth areas and restricted areas of one box, names each cell from the ENC product catalogue, and
writes `app/data/chart/noaa-enc-<box>.geojson`. No test and no plan runs it.

    uv run python scripts/record-chart.py              # every box in chart_recording.BOXES
    uv run python scripts/record-chart.py cattle-pass     # one box, by name
    uv run python scripts/record-chart.py --list          # the boxes, and what each covers

The day the copy was taken travels in the file's metadata, so a finding can say how old its chart
is.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

# The service is a directory of modules, not an installed package: `app` is importable from the
# project root, which is also how uvicorn and the tests find it.
API_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(API_ROOT))

from app import chart_recording  # noqa: E402 - after the path, so `app` resolves

# The recordings travel with the app, so the script writes beside the adapter that reads them.
CHART_DIR = API_ROOT / "app" / "data" / "chart"


def main(argv: list[str] | None = None) -> int:
    """Record the named boxes, or every box, and say what each file took."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("boxes", nargs="*", help="box names; none records every box")
    parser.add_argument(
        "--directory",
        default=str(CHART_DIR),
        help="where the recordings are written (default: app/data/chart)",
    )
    parser.add_argument("--list", action="store_true", help="name the boxes and stop")
    arguments = parser.parse_args(argv)

    known = {box.name: box for box in chart_recording.BOXES}
    if arguments.list:
        for box in chart_recording.BOXES:
            print(f"{box.name}: {box.envelope}")
        return 0
    wanted = arguments.boxes or sorted(known)
    unknown = [name for name in wanted if name not in known]
    if unknown:
        print(f"no box named {', '.join(unknown)}; the boxes are {', '.join(sorted(known))}")
        return 2
    for name in wanted:
        path = chart_recording.record(known[name], directory=arguments.directory)
        print(f"wrote {path} ({path.stat().st_size:,} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
