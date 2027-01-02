#!/usr/bin/env python3
"""Check GPX marks against the shipped GLOBE 1 km land grid and move land marks to water (SCRUM-1394).

A local tool, not a hosted service: run it from the repository with its shipped land grid
(`apps/api/app/data/land_mask_1km.bin.z`, read through `app/land_mask.py`).

    python3 scripts/gpx-land-check.py FILE [FILE ...]          # check only
    python3 scripts/gpx-land-check.py --fix FILE [FILE ...]    # write <name>.fixed.gpx
    python3 scripts/gpx-land-check.py --fix --out DIR FILE ... # write into DIR

A FILE may be a path or a glob pattern, and one run takes as many as it is given. Every `wpt`,
`rtept` and `trkpt` is a mark. Check mode prints a summary by file and one line per mark on land.
`--fix` moves each mark on the grid's land cells to the centre of the nearest cell that is water in
that cell and in all 8 neighbour cells, writes a new file, and prints the before and after summary
and each move. The grid is a coarse estimate, not a chart decision: open a fixed file in the app to
verify the rounding side and the route, then accept the move or edit it.
"""

from __future__ import annotations

import argparse
import glob
import math
import sys
from dataclasses import dataclass
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "apps" / "api"))

from app import land_mask  # noqa: E402 - the shipped grid lives in the API app
from app.land_mask import (  # noqa: E402
    MASK_COLS,
    MASK_LAT_TOP,
    MASK_LON_LEFT,
    MASK_ROWS,
)

POINT_TAGS = frozenset({"wpt", "rtept", "trkpt"})
# How far from a land mark the search for an open-water cell looks: 60 cells is about 60 km. A cell
# with water in all 8 neighbours is not on the shoreline; beyond this the grid has no answer near.
MAX_SEARCH_CELLS = 60
CELL_DEG = land_mask.MASK_CELL_DEG


@dataclass(frozen=True)
class Mark:
    """One GPX point: its element, kind, name and position."""

    kind: str
    name: str
    latitude: float
    longitude: float


@dataclass(frozen=True)
class Moved:
    """One mark moved by `--fix`, with the distance in metres."""

    mark: Mark
    latitude: float
    longitude: float
    metres: float


def _local(tag: str) -> str:
    """The local name of a possibly namespace-qualified tag."""
    return tag.rsplit("}", 1)[-1]


def _namespace(root: ET.Element) -> str:
    """The GPX namespace of the document, or an empty string when it has none."""
    return root.tag[1:].split("}", 1)[0] if root.tag.startswith("{") else ""


def _load_tree(path: Path) -> tuple[ET.ElementTree, str]:
    """Parse a GPX file and return its tree and GPX namespace; raises OSError or ParseError."""
    for _event, (prefix, uri) in ET.iterparse(path, events=("start-ns",)):
        # Keep the document's own prefixes for extension elements so the file reads the same.
        ET.register_namespace(prefix, uri)
    tree = ET.parse(path)
    return tree, _namespace(tree.getroot())


def _marks(root: ET.Element, namespace: str) -> list[Mark]:
    """Every wpt, rtept and trkpt in document order, with its name when it carries one."""
    name_tag = f"{{{namespace}}}name" if namespace else "name"
    marks: list[Mark] = []
    for element in root.iter():
        kind = _local(element.tag)
        if kind not in POINT_TAGS:
            continue
        name = element.findtext(name_tag) or element.findtext(
            f"{{{namespace}}}desc" if namespace else "desc"
        )
        marks.append(
            Mark(
                kind=kind,
                name=(name or "").strip() or "(unnamed)",
                latitude=float(element.attrib["lat"]),
                longitude=float(element.attrib["lon"]),
            )
        )
    return marks


def _cell_of(latitude: float, longitude: float) -> tuple[int, int]:
    """The grid row and column that hold a position."""
    row = min(MASK_ROWS - 1, max(0, math.floor((MASK_LAT_TOP - latitude) / CELL_DEG)))
    column = min(MASK_COLS - 1, max(0, math.floor((longitude - MASK_LON_LEFT) / CELL_DEG)))
    return row, column


def _centre(row: int, column: int) -> tuple[float, float]:
    """The latitude and longitude at the centre of a grid cell."""
    latitude = MASK_LAT_TOP - (row + 0.5) * CELL_DEG
    longitude = MASK_LON_LEFT + (column + 0.5) * CELL_DEG
    return latitude, longitude


def _distance_m(start: tuple[float, float], end: tuple[float, float]) -> float:
    """Great-circle distance between two positions in metres."""
    lat1, lon1, lat2, lon2 = map(math.radians, (start[0], start[1], end[0], end[1]))
    h = (
        math.sin((lat2 - lat1) / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    )
    return 2 * 6_371_000 * math.asin(math.sqrt(h))


def nearest_water_cell(
    latitude: float, longitude: float, grid: land_mask.LandGrid
) -> tuple[float, float] | None:
    """The centre of the nearest water cell with water in all 8 neighbours, or None.

    The search widens one ring of cells at a time and picks the nearest safe cell on the first ring
    that holds one, so the result is the closest open-water cell within `MAX_SEARCH_CELLS`.
    """
    row0, column0 = _cell_of(latitude, longitude)
    for radius in range(0, MAX_SEARCH_CELLS + 1):
        best: tuple[float, float, float] | None = None
        for drow in range(-radius, radius + 1):
            for dcolumn in range(-radius, radius + 1):
                if max(abs(drow), abs(dcolumn)) != radius:
                    continue
                row, column = row0 + drow, column0 + dcolumn
                if row < 1 or column < 1 or row >= MASK_ROWS - 1 or column >= MASK_COLS - 1:
                    continue
                if any(
                    grid.is_land(*_centre(row + dr, column + dc))
                    for dr in (-1, 0, 1)
                    for dc in (-1, 0, 1)
                ):
                    continue
                candidate = _centre(row, column)
                distance = _distance_m((latitude, longitude), candidate)
                if best is None or distance < best[0]:
                    best = (distance, candidate[0], candidate[1])
        if best is not None:
            return best[1], best[2]
    return None


def _summary(name: str, count: int, on_land: int, passed: bool) -> str:
    """One file's summary line: name, mark count, marks on land and PASS or FAIL."""
    return (
        f"{name}: {count} marks, {on_land} on land, {'PASS' if passed else 'FAIL'}"
    )


def _resolve(patterns: list[str]) -> list[Path]:
    """The files named by paths and glob patterns, in the order given, without duplicates."""
    files: list[Path] = []
    seen: set[Path] = set()
    for pattern in patterns:
        candidate = Path(pattern)
        if candidate.exists():
            matches = [candidate]
        else:
            matches = [Path(match) for match in sorted(glob.glob(pattern, recursive=True))]
        if not matches:
            raise FileNotFoundError(f"no file matches {pattern}")
        for match in matches:
            if match.is_dir():
                raise IsADirectoryError(f"{match} is a directory")
            resolved = match.resolve()
            if resolved not in seen:
                seen.add(resolved)
                files.append(match)
    return files


def _check(
    path: Path, grid: land_mask.LandGrid, *, quiet: bool = False
) -> tuple[list[Mark], list[Mark]]:
    """Print and return the marks and the marks on land for one file; raises on a read error."""
    tree, namespace = _load_tree(path)
    marks = _marks(tree.getroot(), namespace)
    on_land = [mark for mark in marks if grid.is_land(mark.latitude, mark.longitude)]
    if not quiet:
        print(_summary(path.name, len(marks), len(on_land), not on_land))
        for mark in on_land:
            print(
                f"  {mark.name} ({mark.kind}) {mark.latitude:.4f}, {mark.longitude:.4f}  "
                f"{grid.source}"
            )
    return marks, on_land


def _fix(path: Path, grid: land_mask.LandGrid, out_dir: Path | None) -> bool:
    """Check one file, move its marks on land to water and write a new GPX; True when it passes."""
    tree, namespace = _load_tree(path)
    root = tree.getroot()
    marks = _marks(root, namespace)
    found = [mark for mark in marks if grid.is_land(mark.latitude, mark.longitude)]
    print(_summary(path.name, len(marks), len(found), not found))
    for mark in found:
        print(
            f"  {mark.name} ({mark.kind}) {mark.latitude:.4f}, {mark.longitude:.4f}  {grid.source}"
        )
    if not found:
        return True

    # A new name beside the input (or in --out), so the input file is never written to.
    destination = (out_dir if out_dir is not None else path.parent) / f"{path.stem}.fixed.gpx"

    moved: list[Moved] = []
    elements = [
        element
        for element in root.iter()
        if _local(element.tag) in POINT_TAGS
    ]
    for element, mark in zip(elements, marks, strict=True):
        if not grid.is_land(mark.latitude, mark.longitude):
            continue
        water = nearest_water_cell(mark.latitude, mark.longitude, grid)
        if water is None:
            print(
                f"{path.name}: no water cell found within {MAX_SEARCH_CELLS} km of "
                f"{mark.name} at {mark.latitude:.4f}, {mark.longitude:.4f}",
                file=sys.stderr,
            )
            return False
        latitude, longitude = water
        element.set("lat", f"{latitude:.6f}")
        element.set("lon", f"{longitude:.6f}")
        moved.append(
            Moved(
                mark=mark,
                latitude=latitude,
                longitude=longitude,
                metres=_distance_m((mark.latitude, mark.longitude), water),
            )
        )

    destination.parent.mkdir(parents=True, exist_ok=True)
    tree.write(destination, encoding="UTF-8", xml_declaration=True)

    # Read the written file back so "after" is a check of what is on disk, not a guess.
    written, written_ns = _load_tree(destination)
    after = _marks(written.getroot(), written_ns)
    still = [mark for mark in after if grid.is_land(mark.latitude, mark.longitude)]
    print(_summary(destination.name, len(after), len(still), not still))
    for move in moved:
        print(
            f"  moved {move.mark.name} ({move.mark.kind}): "
            f"{move.mark.latitude:.4f}, {move.mark.longitude:.4f} -> "
            f"{move.latitude:.4f}, {move.longitude:.4f}, {move.metres:.0f} m"
        )
    if still:
        print(f"{destination.name}: {len(still)} marks are still on land", file=sys.stderr)
        return False
    return True


def main(argv: list[str] | None = None) -> int:
    """Run the check or the fix over every file; 0 when every file passes, 1 otherwise."""
    parser = argparse.ArgumentParser(
        description=(
            "Check GPX marks against the shipped GLOBE 1 km land grid, "
            "and move land marks to water."
        )
    )
    parser.add_argument("files", nargs="+", metavar="FILE", help="a GPX path or glob pattern")
    parser.add_argument(
        "--fix",
        action="store_true",
        help="move marks on land to the nearest open-water cell and write <name>.fixed.gpx",
    )
    parser.add_argument("--out", metavar="DIR", help="folder for the fixed files (with --fix)")
    args = parser.parse_args(argv)
    if args.out is not None and not args.fix:
        parser.error("--out needs --fix")

    grid = land_mask.load()
    if grid is None:
        print(f"the land grid could not be read: {land_mask.MASK_PATH}", file=sys.stderr)
        return 1
    try:
        files = _resolve(args.files)
    except (FileNotFoundError, IsADirectoryError) as error:
        print(str(error), file=sys.stderr)
        return 1

    passed = True
    out_dir = Path(args.out) if args.out is not None else None
    for path in files:
        try:
            if args.fix:
                result = _fix(path, grid, out_dir)
            else:
                _marks_found, on_land = _check(path, grid)
                result = not on_land
        except (OSError, ET.ParseError, KeyError, ValueError) as error:
            print(f"{path.name}: cannot be read: {error}", file=sys.stderr)
            result = False
        passed = passed and result
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
