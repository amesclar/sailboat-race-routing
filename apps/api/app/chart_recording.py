"""Record NOAA ENC harbour extracts for the raced boxes (SCRUM-957).

The check reads one recording per venue, and the repository held San Francisco Bay only, so the San
Juan and Whidbey water had no chart. This module is the recorder: it asks the ENC Direct to GIS
service for one box, keeps the depth areas charted shallower than `SHALLOW_DEPTH_M` and the
restricted areas, and writes them as a GeoJSON `FeatureCollection` whose `metadata` names the
service, the licence and every cell with its edition, update and compilation scale — the fields
`app/chart_data.py` refuses a recording without.

**A recording, not a chart.** The run of this module is a person's decision and a commit: the file
travels with `app/data/chart/`, no test and no plan touches the network, and the day the copy was
taken travels in the file. The cells named in the metadata are the cells the kept features come
from, so a recording never claims a chart it does not quote.

The service pages its answer, one `PAGE` at a time, and a page that repeats or the last page ends
the fetch. A failed fetch is an error naming the layer, because a half-written recording that
reads as clear water is worse than no recording at all.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

# The service, the catalogue of its cells, and the two layers a chart recording keeps. Layer 227 is
# Depth_Area, 197 is Restricted_Area; ENC Direct to GIS publishes both as GeoJSON.
SERVICE = "https://gis.charttools.noaa.gov/arcgis/rest/services/encdirect/enc_harbour/MapServer"
CATALOG = "https://charts.noaa.gov/ENCs/ENCProdCat.xml"
LICENCE = "public domain (17 U.S.C. 105)"
SOURCE = "NOAA ENC Direct to GIS, encdirect/enc_harbour, Depth_Area and Restricted_Area"

# The service's own page size, one answer's deadline, and the digits a corner keeps. Seven decimals
# is about a centimetre: rounding to a metre turns the service's dense rings into corners that
# coincide, and a ring with a repeated corner can read as one that crosses itself.
PAGE = 1_000
TIMEOUT_S = 90
DECIMALS = 7

# The service field that names the cell a feature was charted from, and the one that carries the
# shallow value the depth filter reads.
CELL_FIELD = "DSNM"


@dataclass(frozen=True)
class Box:
    """One raced box: the name its file carries and its extent in degrees."""

    name: str
    west: float
    south: float
    east: float
    north: float

    @property
    def envelope(self) -> str:
        """The box in the service's `west,south,east,north` order."""
        return f"{self.west},{self.south},{self.east},{self.north}"

    @property
    def filename(self) -> str:
        """The file this box is recorded as, named so a reader knows the box and the source."""
        return f"noaa-enc-{self.name}.geojson"


# The boxes the reference races sail. One file per box keeps a commit small: Deception and Wasp
# Passages, Cattle Pass on San Juan Channel, and Admiralty Inlet south of them.
BOXES: tuple[Box, ...] = (
    Box("deception-wasp", -122.72, 48.38, -122.58, 48.46),
    Box("cattle-pass", -123.00, 48.44, -122.90, 48.52),
    Box("admiralty-inlet", -122.85, 48.02, -122.65, 48.18),
)

# The layer, its filter and the fields it is asked for, in the order a recording writes them.
LAYERS: tuple[tuple[str, str, str], ...] = (
    ("227", "DRVAL1 < 5", "OBJL,DRVAL1,DRVAL2,DSNM"),
    ("197", "1=1", "OBJL,DSNM,OBJNAM,INFORM"),
)

Opener = Callable[[str, float], bytes]


class RecordingFailed(Exception):
    """The service did not answer, in the one sentence a person running the recorder reads."""


@dataclass(frozen=True)
class Cell:
    """One ENC cell as the catalogue describes it: its edition, its update and its scale."""

    name: str
    edition: str
    update: str
    compilation_scale: int | None

    def as_metadata(self) -> dict[str, str | int]:
        """The shape `app/chart_data.py` reads, with an unknown scale left out, not guessed."""
        row: dict[str, str | int] = {"edition": self.edition, "update": self.update}
        if self.compilation_scale is not None:
            row["compilation_scale"] = self.compilation_scale
        return row


def query_url(layer: str, where: str, fields: str, box: Box, *, offset: int = 0) -> str:
    """The query that asks one layer for one page of a box, in the order the README documents."""
    parameters = urllib.parse.urlencode(
        {
            "where": where,
            "geometry": box.envelope,
            "geometryType": "esriGeometryEnvelope",
            "inSR": "4326",
            "outSR": "4326",
            "outFields": fields,
            "returnGeometry": "true",
            "resultOffset": offset,
            "resultRecordCount": PAGE,
            "f": "geojson",
        },
        safe="<>=,",
        quote_via=urllib.parse.quote,
    )
    return f"{SERVICE}/{layer}/query?{parameters}"


def _open(url: str, timeout: float) -> bytes:  # pragma: no cover - the network, replaced in tests
    """Read one answer from the service, as bytes."""
    with urllib.request.urlopen(url, timeout=timeout) as answer:
        return bytes(answer.read())


def _read(url: str, *, opener: Opener, timeout: float) -> bytes:
    """One answer from the service, refused with the code or the deadline that stopped it."""
    try:
        return opener(url, timeout)
    except urllib.error.HTTPError as error:
        raise RecordingFailed(f"the chart service answered {error.code} for {url}") from error
    except (urllib.error.URLError, TimeoutError, OSError) as error:
        raise RecordingFailed(f"the chart service did not answer within {timeout:.0f} s") from error


def _page(url: str, *, opener: Opener, timeout: float) -> list[dict[str, Any]]:
    """One answer's features, refused when it is not a GeoJSON answer or the service says no."""
    body = _read(url, opener=opener, timeout=timeout)
    try:
        document: Any = json.loads(body)
    except ValueError as error:
        raise RecordingFailed(
            "the chart service answered with something that is not GeoJSON"
        ) from error
    if not isinstance(document, dict):
        raise RecordingFailed("the chart service answered with something that is not GeoJSON")
    if "error" in document:
        detail = document["error"]
        message = detail.get("message") if isinstance(detail, dict) else None
        raise RecordingFailed(
            f"the chart service refused the query: {message or 'no reason given'}"
        )
    features = document.get("features")
    if not isinstance(features, list):
        raise RecordingFailed("the chart service answered without a feature list")
    return [feature for feature in features if isinstance(feature, dict)]


def fetch(box: Box, *, opener: Opener = _open, timeout: float = TIMEOUT_S) -> list[dict[str, Any]]:
    """Every feature the two layers hold for the box, paging until the service has no more."""
    features: list[dict[str, Any]] = []
    for layer, where, fields in LAYERS:
        offset = 0
        while True:
            url = query_url(layer, where, fields, box, offset=offset)
            page = _page(url, opener=opener, timeout=timeout)
            features.extend(page)
            if len(page) < PAGE:
                break
            offset += len(page)
    if not features:
        raise RecordingFailed(f"the chart service holds nothing for {box.name}")
    return features


def cells_of(features: Iterable[dict[str, Any]]) -> set[str]:
    """The cells the features were charted from: the cell name is the part before the suffix."""
    cells: set[str] = set()
    for feature in features:
        properties = feature.get("properties")
        if not isinstance(properties, dict):
            continue
        name = str(properties.get(CELL_FIELD) or "").split(".")[0]
        if name:
            cells.add(name)
    return cells


def catalog(xml: bytes, cells: Iterable[str]) -> dict[str, Cell]:
    """The catalogue's row for each cell, so the recording can name its edition and its scale.

    A cell the catalogue does not row — a withdrawn cell, or one the service still answers from — is
    kept with its edition and update unknown rather than dropped: the copy quotes the cell, and
    saying `?` is honest where inventing an edition would not be.
    """
    try:
        root = ET.fromstring(xml)
    except ET.ParseError as error:
        raise RecordingFailed(f"the ENC product catalogue is not XML: {error}") from error
    wanted = set(cells)
    found: dict[str, Cell] = {}
    for element in root.iter("cell"):
        name = element.findtext("name")
        if name is None or name not in wanted:
            continue
        scale = element.findtext("cscale") or ""
        found[name] = Cell(
            name=name,
            edition=element.findtext("edtn") or "?",
            update=element.findtext("updn") or "?",
            compilation_scale=int(scale) if scale.isdigit() else None,
        )
    for name in sorted(wanted - set(found)):
        found[name] = Cell(name=name, edition="?", update="?", compilation_scale=None)
    return found


def recording(
    box: Box,
    features: Sequence[dict[str, Any]],
    cells: dict[str, Cell],
    *,
    retrieved_at: datetime,
) -> dict[str, Any]:
    """The FeatureCollection a commit carries: the service's features, and the metadata."""
    missing = cells_of(features) - set(cells)
    if missing:
        raise RecordingFailed(
            f"the recording has no row for {sorted(missing)}, so it could not say which chart its "
            "features came from"
        )
    return {
        "type": "FeatureCollection",
        "metadata": {
            "source": SOURCE,
            "licence": LICENCE,
            "retrieved_at": retrieved_at.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "cells": {name: cells[name].as_metadata() for name in sorted(cells)},
            "box": {
                "name": box.name,
                "west": box.west,
                "south": box.south,
                "east": box.east,
                "north": box.north,
            },
        },
        "features": [_rounded(feature) for feature in features],
    }


def _rounded(feature: dict[str, Any]) -> dict[str, Any]:
    """The feature with its corners cut to `DECIMALS`, finer than the chart it came from."""
    geometry = feature.get("geometry")
    if isinstance(geometry, dict) and geometry.get("type") == "Polygon":
        rings = geometry.get("coordinates")
        if isinstance(rings, list):
            geometry = {**geometry, "coordinates": [_ring(ring) for ring in rings]}
            return {**feature, "geometry": geometry}
    return feature


def _ring(ring: object) -> list[list[float]]:
    """One ring with every corner rounded, repeats dropped, and its closing corner kept closed."""
    if not isinstance(ring, list):
        return []
    corners: list[list[float]] = []
    for corner in ring:
        if not isinstance(corner, list) or len(corner) < 2:
            continue
        point = [round(float(corner[0]), DECIMALS), round(float(corner[1]), DECIMALS)]
        if not corners or corners[-1] != point:
            corners.append(point)
    return corners


def write(path: str | Path, payload: dict[str, Any]) -> Path:
    """Write the recording, one compact line, so a diff of it stays a diff of data."""
    file = Path(path)
    file.write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")
    return file


def record(
    box: Box,
    *,
    directory: str | Path,
    opener: Opener = _open,
    retrieved_at: datetime | None = None,
    timeout: float = TIMEOUT_S,
) -> Path:
    """Fetch one box, name its cells from the catalogue, and write it into `directory`."""
    features = fetch(box, opener=opener, timeout=timeout)
    wanted = cells_of(features)
    xml = _read(CATALOG, opener=opener, timeout=timeout)
    payload = recording(
        box,
        features,
        catalog(xml, wanted),
        retrieved_at=retrieved_at or datetime.now(UTC),
    )
    return write(Path(directory) / box.filename, payload)
