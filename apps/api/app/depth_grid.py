"""The 1 km depth grid's build code, for the script and for a recording job (SCRUM-845, SCRUM-917).

`scripts/build-depth-mask.py` builds the committed asset from the recordings in `app/data/depth/`;
`app/depth_recording.py` builds a one-box asset from the areas it has just fetched. Both call this
module, so there is one grid and not a copy of it per caller. It reads GeoJSON and writes bytes with
the standard library alone: no network and no raster library.

A recording is a FeatureCollection of NOAA ENC `DEPARE` areas, each carrying `DRVAL1` (the
shallow bound of the band, metres, MLLW) and `DRVAL2`. One byte per 0.008333° cell holds the
shallowest bound any recorded area gives for that cell, in decimetres, 0 where no area covers it.
"""

from __future__ import annotations

import gzip
import json
import math
import zlib
from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast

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


# A ring as longitude/latitude pairs, its four edges, and an area: its rings and its shallow bound.
Ring = list[tuple[float, float]]
RingBox = tuple[Ring, tuple[float, float, float, float]]
Area = tuple[list[RingBox], float]


@dataclass(frozen=True)
class Recording:
    """One recorded water: its file, the box it is built over, the name a warning uses, its day."""

    name: str
    path: Path
    west: float
    south: float
    cols: int
    rows: int
    retrieved: str


@dataclass(frozen=True)
class Box:
    """A box snapped outward to whole cells, which is the shape a recording is built over."""

    west: float
    south: float
    cols: int
    rows: int

    @property
    def east(self) -> float:
        return self.west + self.cols * CELL_DEG

    @property
    def north(self) -> float:
        return self.south + self.rows * CELL_DEG


def box_for(west: float, south: float, east: float, north: float) -> Box:
    """The whole cells that hold a box: no fetched area at its edge is dropped by rounding."""
    low_west = math.floor(round(west / CELL_DEG, 6)) * CELL_DEG
    low_south = math.floor(round(south / CELL_DEG, 6)) * CELL_DEG
    high_east = math.ceil(round(east / CELL_DEG, 6)) * CELL_DEG
    high_north = math.ceil(round(north / CELL_DEG, 6)) * CELL_DEG
    return Box(
        west=low_west,
        south=low_south,
        cols=max(1, round((high_east - low_west) / CELL_DEG)),
        rows=max(1, round((high_north - low_south) / CELL_DEG)),
    )


def read_recording(recording: Recording) -> dict[str, Any]:
    """The GeoJSON document of a recording, plain or gzipped."""
    body = recording.path.read_bytes()
    if recording.path.suffix == ".gz":
        body = gzip.decompress(body)
    return cast(dict[str, Any], json.loads(body))


def rings(geometry: dict[str, Any]) -> list[Ring]:
    """Every ring of a Polygon or MultiPolygon, as longitude/latitude pairs."""
    if geometry["type"] == "Polygon":
        return [[(float(x), float(y)) for x, y in ring] for ring in geometry["coordinates"]]
    return [
        [(float(x), float(y)) for x, y in ring]
        for polygon in geometry["coordinates"]
        for ring in polygon
    ]


def bbox(ring: Ring) -> tuple[float, float, float, float]:
    """The ring's west, south, east and north edges."""
    xs = [point[0] for point in ring]
    ys = [point[1] for point in ring]
    return min(xs), min(ys), max(xs), max(ys)


def inside(ring: Ring, longitude: float, latitude: float) -> bool:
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
    """The recorded areas, filed by bucket so a sample tests only the polygons near it."""

    def __init__(self) -> None:
        self.buckets: dict[tuple[int, int], list[Area]] = {}
        self.big: list[Area] = []

    def add(self, area: Area) -> None:
        """File an area under every bucket its rings touch, or under `big` when they span many."""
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

    def near(self, longitude: float, latitude: float) -> list[Area]:
        """The areas that could cover a point."""
        return (
            self.buckets.get(
                (math.floor(longitude / BUCKET_DEG), math.floor(latitude / BUCKET_DEG)), []
            )
            + self.big
        )


def depth_at(areas: list[Area], longitude: float, latitude: float) -> float | None:
    """The shallowest bound of any area covering a point, or `None` when none does.

    Every ring of an area is tested with the even-odd rule, so a hole in a shallow area (deeper
    water inside it) is honoured rather than filled.
    """
    shallowest: float | None = None
    for rings_of_area, bound in areas:
        hit = False
        for ring, box in rings_of_area:
            if (
                box[0] <= longitude <= box[2]
                and box[1] <= latitude <= box[3]
                and inside(ring, longitude, latitude)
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


def build(recordings: tuple[Recording, ...] | list[Recording]) -> bytes:
    """The packed asset: a header naming every box, a newline, then the cells in order."""
    boxes = []
    offset = 0
    body = bytearray()
    for recording in recordings:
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
        "retrieved": max(recording.retrieved for recording in recordings),
        "source": f"{SOURCE}: {', '.join(recording.name for recording in recordings)}",
    }
    line = json.dumps(header, sort_keys=True, separators=(",", ":")).encode()
    return zlib.compress(line + b"\n" + bytes(body), 9)
