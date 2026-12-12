"""Chart data for the route check: one adapter per source, recorded once (SCRUM-658).

The check used to depend on a polygon file an operator drew. This module turns two published chart
sources into the same `Obstacle` the operator's file produces, so `app/constraints.py` keeps taking
one set of polygons and does not care where they came from:

- **OpenStreetMap** (ODbL), recorded from the OSM API for a venue: coastline and island rings become
  `land`, and a shoal, rock or reef area becomes `shoal`.
- **NOAA ENC** (public domain, through the ENC Direct to GIS service), recorded as GeoJSON: a depth
  area charted shallower than `SHALLOW_DEPTH_M` becomes `shoal`, and a restricted area becomes
  `restricted`. The cell, its edition and its compilation scale travel in the recorded metadata and
  in the source string every finding repeats.

**A recording, not a live fetch.** Parsing happens against committed responses, so no test and no
plan touches the network, and the answer names the day the copy was taken. A source that is present
but unusable is a `ConstraintRefusal` naming the file and the field at fault — never an empty set,
because an empty set reads as clear water.

**A hole is kept, and so is a second part** (SCRUM-956). A depth area with islands cut out of it
carries those rings as holes, and a `MultiPolygon` becomes one obstacle per part, so the check reads
the water the chart drew rather than skipping 18 % of the depth areas. A malformed ring is still
refused by name. `app/data/chart/README.md` lists what is left out and why.
"""

from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET
from collections.abc import Callable, Iterable
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from typing import Any

from app.constraints import ConstraintRefusal, Obstacle, ObstacleSet, Position

# The copy bundled with the image: `app/data/` travels with `app/`, so an image needs no download
# and no volume to have chart data. `CHART_DIR` renames it for a deployment with its own recording.
CHART_DIR = Path(__file__).resolve().parent / "data" / "chart"

# The depth a charted area has to fall below to count as a shoal. A policy, not chart data: the
# extract keeps `DRVAL1` and this line decides what the check does with it. Five metres clears a
# J/120's 2.1 m draft with room for a sea, and SCRUM-845 replaces the constant with the boat's own
# draft against the router's depth mask.
SHALLOW_DEPTH_M = 5.0

# S-57 object codes this service returns: DEPARE is a depth area, RESARE a restricted area.
_DEPARE = 42
_RESARE = 112

# The suffixes an adapter reads, and the ones that are documentation rather than chart data.
_ADAPTERS_KEY = ".osm"
_IGNORED_SUFFIXES = frozenset({".md", ".txt"})

_OSM_SOURCE = "OpenStreetMap coastline and seamark areas (ODbL)"
_OSM_RETRIEVED = re.compile(r"retrieved_at:\s*([^\s;]+)")
_OSM_LAND_PLACES = frozenset({"island", "islet"})
_OSM_SHALLOW_NATURAL = frozenset({"shoal", "rock", "reef"})
_OSM_SHALLOW_SEAMARK = frozenset({"shoal", "rock"})


def read_osm(path: str | Path) -> ObstacleSet:
    """The OpenStreetMap extract at `path` as land and shoal polygons.

    The extract is the OSM API's own XML for one bounding box, with one comment added at the top
    naming the day it was taken. Only closed ways whose tags say what the area is become polygons:
    a way that is not closed cannot be an area, and is refused rather than guessed at.
    """
    file = Path(path)
    try:
        raw = file.read_text(encoding="utf-8")
    except OSError as error:
        raise ConstraintRefusal(
            f"the OpenStreetMap extract {file} could not be read: {error}"
        ) from error
    note = _OSM_RETRIEVED.search(raw)
    if note is None:
        raise ConstraintRefusal(
            f"the OpenStreetMap extract {file} names no retrieved_at date, so nothing says how old "
            "its shoreline is"
        )
    retrieved_at = _moment(note.group(1), where=f"the OpenStreetMap extract {file}")
    try:
        root = ET.fromstring(raw)
    except ET.ParseError as error:
        raise ConstraintRefusal(f"the OpenStreetMap extract {file} is not XML: {error}") from error
    nodes: dict[str, Position] = {}
    for node in root.findall("node"):
        latitude, longitude = node.get("lat"), node.get("lon")
        try:
            if latitude is None or longitude is None:
                raise ValueError("no position")
            nodes[str(node.get("id"))] = (float(latitude), float(longitude))
        except ValueError as error:
            raise ConstraintRefusal(
                f"the OpenStreetMap extract {file} has a node without a position"
            ) from error
    obstacles: list[Obstacle] = []
    for way in root.findall("way"):
        tags = {str(tag.get("k")): str(tag.get("v")) for tag in way.findall("tag")}
        kind = _osm_kind(tags)
        if kind is None:
            continue
        identifier = str(way.get("id"))
        refs = [str(nd.get("ref")) for nd in way.findall("nd")]
        if len(refs) < 4 or refs[0] != refs[-1]:
            raise ConstraintRefusal(
                f"the OpenStreetMap way {identifier} is tagged {kind} but is not a closed ring, so "
                "it cannot be an area the check tests"
            )
        try:
            ring = tuple(nodes[ref] for ref in refs[:-1])
        except KeyError as error:
            raise ConstraintRefusal(
                f"the OpenStreetMap way {identifier} names node {error.args[0]} that the extract "
                "does not carry"
            ) from error
        obstacles.append(Obstacle(name=_osm_name(tags, identifier), kind=kind, ring=ring))
    if not obstacles:
        raise ConstraintRefusal(
            f"the OpenStreetMap extract {file} holds no coastline, island or seamark area"
        )
    return ObstacleSet(source=_OSM_SOURCE, retrieved_at=retrieved_at, obstacles=tuple(obstacles))


def read_noaa(path: str | Path) -> ObstacleSet:
    """The recorded NOAA ENC response at `path` as shoal and restricted-area polygons.

    The file is a GeoJSON FeatureCollection whose `metadata` member names the service, the licence,
    the day of the copy and one entry per cell with its edition and compilation scale. A feature
    names its cell, so a copy whose metadata does not describe a cell it uses is refused: the
    answer must be able to say which chart it was checked against.
    """
    file = Path(path)
    try:
        raw = file.read_text(encoding="utf-8")
    except OSError as error:
        raise ConstraintRefusal(
            f"the NOAA ENC extract {file} could not be read: {error}"
        ) from error
    try:
        payload: Any = json.loads(raw)
    except json.JSONDecodeError as error:
        raise ConstraintRefusal(f"the NOAA ENC extract {file} is not JSON: {error}") from error
    if not isinstance(payload, dict):
        raise ConstraintRefusal(f"the NOAA ENC extract {file} is not a GeoJSON object")
    metadata = payload.get("metadata")
    if not isinstance(metadata, dict):
        raise ConstraintRefusal(f"the NOAA ENC extract {file} has no metadata member")
    where = f"the NOAA ENC extract {file}"
    _text(metadata, "source", where=where)
    _text(metadata, "licence", where=where)
    retrieved_at = _moment(_text(metadata, "retrieved_at", where=where), where=where)
    cells = metadata.get("cells")
    if not isinstance(cells, dict) or not cells:
        raise ConstraintRefusal(f"{where}: cells must be a non-empty object of cell to edition")
    features = payload.get("features")
    if not isinstance(features, list) or not features:
        raise ConstraintRefusal(f"{where}: features must be a non-empty list")
    obstacles: list[Obstacle] = []
    for index, feature in enumerate(features):
        obstacles.extend(_noaa_obstacle(feature, cells=cells, where=f"{where}: features[{index}]"))
    if not obstacles:
        raise ConstraintRefusal(
            f"the NOAA ENC extract {file} holds no shallow depth area and no restricted area"
        )
    return ObstacleSet(
        source=_noaa_source(cells), retrieved_at=retrieved_at, obstacles=tuple(obstacles)
    )


@lru_cache(maxsize=4)
def load(directory: str | Path = CHART_DIR) -> ObstacleSet | None:
    """Every recording in `directory`, merged, or `None` when there is no directory or no file.

    `None` is the honest "this deployment has no chart data" case the check already turns into a
    warning. A file that is there and cannot be used is a refusal naming it, because dropping it
    would make a chart the answer never read look like clear water.
    """
    root = Path(directory)
    if not root.is_dir():
        return None
    sets: list[ObstacleSet] = []
    for file in sorted(root.iterdir()):
        if not file.is_file() or file.name.startswith("."):
            continue
        suffix = file.suffix.lower()
        adapter = _ADAPTERS.get(suffix)
        if adapter is None:
            if suffix in _IGNORED_SUFFIXES:
                continue
            raise ConstraintRefusal(
                f"the chart directory holds {file.name}, and no adapter reads {suffix}"
            )
        sets.append(adapter(file))
    return combine(sets)


def available(directory: str | Path = CHART_DIR) -> bool:
    """Whether a chart set can be read, for `/health` to name without asking a route to find out."""
    try:
        return load(directory) is not None
    except ConstraintRefusal:
        return False


def combine(sets: Iterable[ObstacleSet | None]) -> ObstacleSet | None:
    """Merge the sources into the one set the check takes, naming every one of them.

    The retrieval date is the oldest of the copies, because a check is only as fresh as its
    stalest input; `None` in the sequence is a source that is not there and is left out.
    """
    present = [entry for entry in sets if entry is not None]
    if not present:
        return None
    if len(present) == 1:
        return present[0]
    return ObstacleSet(
        source=" and ".join(entry.source for entry in present),
        retrieved_at=min(entry.retrieved_at for entry in present),
        obstacles=tuple(obstacle for entry in present for obstacle in entry.obstacles),
    )


def _osm_kind(tags: dict[str, str]) -> str | None:
    """Which kind of obstacle a way's tags make it, or `None` for a way that is not one."""
    if tags.get("natural") == "coastline" or tags.get("place") in _OSM_LAND_PLACES:
        return "land"
    if tags.get("seamark:type") in _OSM_SHALLOW_SEAMARK:
        return "shoal"
    if tags.get("natural") in _OSM_SHALLOW_NATURAL:
        return "shoal"
    if tags.get("seamark:type") == "restricted_area":
        return "restricted"
    return None


def _osm_name(tags: dict[str, str], identifier: str) -> str:
    """What the finding calls the area: its own name, else the tag and way that made it."""
    named = tags.get("name") or tags.get("seamark:name")
    if named:
        return named
    tag = tags.get("seamark:type") or tags.get("natural") or tags.get("place")
    return f"OpenStreetMap {tag} way {identifier}"


def _noaa_obstacle(feature: object, *, cells: dict[str, Any], where: str) -> list[Obstacle]:
    """One NOAA feature as an obstacle, or nothing when it is water the check does not fence."""
    if not isinstance(feature, dict):
        raise ConstraintRefusal(f"{where} is not a GeoJSON feature")
    properties = feature.get("properties")
    geometry = feature.get("geometry")
    if not isinstance(properties, dict) or not isinstance(geometry, dict):
        raise ConstraintRefusal(f"{where} needs properties and a geometry")
    parts = _noaa_parts(geometry, where=where)
    code = properties.get("OBJL")
    cell = str(properties.get("DSNM") or "").split(".")[0]
    if cell not in cells:
        raise ConstraintRefusal(
            f"{where} names cell {cell!r}, which the metadata does not describe"
        )
    if code == _DEPARE:
        shallow = float(properties.get("DRVAL1") or 0.0)
        if shallow >= SHALLOW_DEPTH_M:
            return []
        deep = float(properties.get("DRVAL2") or 0.0)
        base, kind = f"NOAA ENC {cell} depth area {shallow:g}-{deep:g} m", "shoal"
    elif code == _RESARE:
        charted = properties.get("INFORM") or properties.get("OBJNAM")
        base, kind = f"NOAA ENC {cell} restricted area: {str(charted or 'unnamed')}", "restricted"
    else:
        return []
    return [
        Obstacle(
            name=base if len(parts) == 1 else f"{base} part {index}",
            kind=kind,
            ring=ring,
            holes=holes,
        )
        for index, (ring, holes) in enumerate(parts, start=1)
    ]


def _noaa_parts(
    geometry: dict[str, Any], *, where: str
) -> list[tuple[tuple[Position, ...], tuple[tuple[Position, ...], ...]]]:
    """A feature's geometry as one outer ring and its holes per part (SCRUM-956).

    `Polygon` gives one part, its first ring the area and the rest holes; `MultiPolygon` gives one
    part per polygon. Anything else is refused by name, as is a ring too short to enclose an area.
    """
    kind = geometry.get("type")
    coordinates = geometry.get("coordinates")
    if kind == "Polygon":
        return [_noaa_part(coordinates, where=where)]
    if kind == "MultiPolygon":
        if not isinstance(coordinates, list) or not coordinates:
            raise ConstraintRefusal(f"{where} has no polygon part")
        return [
            _noaa_part(part, where=f"{where} part {index}")
            for index, part in enumerate(coordinates, start=1)
        ]
    raise ConstraintRefusal(f"{where} is {kind}, and only a Polygon or a MultiPolygon is tested")


def _noaa_part(
    coordinates: object, *, where: str
) -> tuple[tuple[Position, ...], tuple[tuple[Position, ...], ...]]:
    """One polygon's rings: the area first, then the holes cut out of it."""
    if not isinstance(coordinates, list) or not coordinates or not isinstance(coordinates[0], list):
        raise ConstraintRefusal(f"{where} has no polygon ring")
    rings = tuple(
        _noaa_ring(ring, where=f"{where} ring {index}")
        for index, ring in enumerate(coordinates, start=1)
    )
    return rings[0], rings[1:]


def _noaa_ring(ring: object, *, where: str) -> tuple[Position, ...]:
    """One ring as positions, refusing a corner that is not a `[longitude, latitude]` pair."""
    if not isinstance(ring, list) or len(ring) < 4:
        raise ConstraintRefusal(
            f"{where} needs at least four corners to enclose an area, not "
            f"{len(ring) if isinstance(ring, list) else 'one list'}"
        )
    corners: list[Position] = []
    for corner in ring:
        pair = corner[:2] if isinstance(corner, list) else []
        numbers = all(isinstance(item, int | float) and not isinstance(item, bool) for item in pair)
        if len(pair) < 2 or not numbers:
            raise ConstraintRefusal(
                f"{where} has a corner that is not a [longitude, latitude] pair"
            )
        corners.append((float(pair[1]), float(pair[0])))
    return tuple(corners)


def _noaa_source(cells: dict[str, Any]) -> str:
    """Every cell the copy carries, with its edition and scale, so a finding can name its chart."""
    parts = []
    for name in sorted(cells):
        entry = cells[name] if isinstance(cells[name], dict) else {}
        scale = entry.get("compilation_scale")
        shown = f"{scale:,}" if isinstance(scale, int) else "?"
        parts.append(
            f"{name} ed.{entry.get('edition', '?')} upd.{entry.get('update', '?')} at 1:{shown}"
        )
    return "NOAA ENC " + ", ".join(parts) + " (public domain)"


def _text(payload: dict[str, Any], field: str, *, where: str) -> str:
    """A non-empty string field, refused by name when it is missing or blank."""
    value = payload.get(field)
    if not isinstance(value, str) or not value.strip():
        raise ConstraintRefusal(f"{where}: {field} must be a non-empty string")
    return value.strip()


def _moment(value: str, *, where: str) -> datetime:
    """An ISO-8601 timestamp that carries a zone: a retrieval time without one is not a time."""
    try:
        moment = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as error:
        raise ConstraintRefusal(f"{where}: {value!r} is not an ISO-8601 timestamp") from error
    if moment.tzinfo is None or moment.utcoffset() is None:
        raise ConstraintRefusal(f"{where}: {value!r} carries no time zone")
    return moment


# The file suffix each adapter reads. Kept at the end so the names above exist when it is built.
_ADAPTERS: dict[str, Callable[[Path], ObstacleSet]] = {
    _ADAPTERS_KEY: read_osm,
    ".geojson": read_noaa,
}
