"""The chart adapters: the bundled recording, and every way a recording can be unusable."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from app import chart_data
from app.chart_data import combine, load, read_noaa, read_osm
from app.constraints import ConstraintRefusal, ObstacleSet

OSM_NOTE = "<!-- retrieved_at: 2026-12-08T00:00:00Z; source: test -->"

CELLS: dict[str, Any] = {
    "US5TESTA": {"edition": 1, "update": 2, "compilation_scale": 12000},
}


def _osm(tmp_path: Path, body: str) -> Path:
    """An OpenStreetMap extract with the retrieval note and the body a test cares about."""
    path = tmp_path / "venue.osm"
    path.write_text(
        f'<?xml version="1.0" encoding="UTF-8"?>\n{OSM_NOTE}\n<osm version="0.6">{body}</osm>',
        encoding="utf-8",
    )
    return path


def _square(identifier: str = "1", tags: str = '<tag k="natural" v="coastline"/>') -> str:
    """A closed square way with nodes 1..4, and whatever tags the test wants on it."""
    nodes = "".join(
        f'<node id="{index}" lat="{lat}" lon="{lon}"/>'
        for index, (lat, lon) in enumerate(
            ((10.0, 20.0), (10.0, 20.01), (10.01, 20.01), (10.01, 20.0)), start=1
        )
    )
    refs = "".join(f'<nd ref="{index}"/>' for index in (1, 2, 3, 4, 1))
    return f'{nodes}<way id="{identifier}">{tags}{refs}</way>'


def _noaa(path: Path, payload: dict[str, Any]) -> Path:
    """A recorded NOAA response written where the adapter reads it."""
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def _feature(**properties: object) -> dict[str, Any]:
    """One GeoJSON feature: a small square whose properties the test names."""
    ring = [[-122.43, 37.82], [-122.42, 37.82], [-122.42, 37.83], [-122.43, 37.83]]
    return {
        "type": "Feature",
        "geometry": {"type": "Polygon", "coordinates": [[*ring, ring[0]]]},
        "properties": {
            "OBJL": 42,
            "DRVAL1": 0.0,
            "DRVAL2": 1.8,
            "DSNM": "US5TESTA.000",
            **properties,
        },
    }


def _collection(features: list[Any], **metadata: object) -> dict[str, Any]:
    """A recording whose metadata is complete unless the test removes a field."""
    meta: dict[str, object] = {
        "source": "NOAA ENC Direct to GIS",
        "licence": "public domain",
        "retrieved_at": "2026-12-08T00:00:00Z",
        "cells": CELLS,
        **metadata,
    }
    return {"type": "FeatureCollection", "metadata": meta, "features": features}


def test_the_bundled_recording_holds_both_sources() -> None:
    """The image carries a shoreline and charted water, and the source names both chart sources."""
    chart = load()
    assert chart is not None
    kinds = {obstacle.kind for obstacle in chart.obstacles}
    assert kinds == {"land", "shoal", "restricted"}
    assert "OpenStreetMap" in chart.source
    assert "US5OAKFG ed.1 upd.2 at 1:12,000" in chart.source
    assert "(public domain)" in chart.source
    assert chart.retrieved_at.year == 2026


def test_the_recorded_shoreline_is_land_with_a_bounding_box() -> None:
    """The OpenStreetMap ring is a real closed way, and its extent is kept for the skip test."""
    chart = load()
    assert chart is not None
    land = [obstacle for obstacle in chart.obstacles if obstacle.kind == "land"]
    assert land
    alcatraz = max(land, key=lambda obstacle: len(obstacle.ring))
    assert 37.82 < alcatraz.bbox[0] < alcatraz.bbox[2] < 37.84
    assert -122.44 < alcatraz.bbox[1] < alcatraz.bbox[3] < -122.41


def test_a_recording_with_no_directory_or_no_file_is_not_an_error(tmp_path: Path) -> None:
    """A deployment without chart data is the `None` the check already warns about."""
    assert load(tmp_path / "missing") is None
    assert load(tmp_path) is None
    assert chart_data.available(tmp_path) is False
    assert chart_data.available() is True


def test_a_file_with_no_adapter_is_refused_by_name(tmp_path: Path) -> None:
    """An unknown file in the directory is a mistake, not something to skip quietly."""
    (tmp_path / "notes.json").write_text("{}", encoding="utf-8")
    with pytest.raises(ConstraintRefusal, match="no adapter reads .json"):
        load(tmp_path)


def test_documentation_beside_the_data_is_ignored(tmp_path: Path) -> None:
    """The README in the bundled directory is not chart data and must not stop a load."""
    (tmp_path / "README.md").write_text("# notes", encoding="utf-8")
    (tmp_path / "extra.txt").write_text("notes", encoding="utf-8")
    assert load(tmp_path) is None


def test_the_openstreetmap_extract_becomes_land_and_shoal_area(tmp_path: Path) -> None:
    """A coastline way is land, a reef way is a shoal, and a cable area is neither."""
    body = (
        _square("1", '<tag k="natural" v="coastline"/>')
        + _square("2", '<tag k="natural" v="reef"/>')
        + _square("3", '<tag k="seamark:type" v="cable_area"/>')
    )
    obstacles = read_osm(_osm(tmp_path, body)).obstacles

    assert [(obstacle.kind, obstacle.name) for obstacle in obstacles] == [
        ("land", "OpenStreetMap coastline way 1"),
        ("shoal", "OpenStreetMap reef way 2"),
    ]


def test_an_island_with_a_name_is_named(tmp_path: Path) -> None:
    """A seamark name or a feature name travels into the finding."""
    body = _square(
        "7",
        '<tag k="place" v="islet"/><tag k="seamark:type" v="rock"/><tag k="name" v="Gull Rock"/>',
    )
    obstacles = read_osm(_osm(tmp_path, body)).obstacles
    assert obstacles[0].kind == "land"
    assert obstacles[0].name == "Gull Rock"


def test_a_seamark_point_area_is_a_shoal(tmp_path: Path) -> None:
    """`seamark:type=shoal` is the other tag the extract can carry."""
    obstacle = read_osm(
        _osm(tmp_path, _square("9", '<tag k="seamark:type" v="shoal"/>'))
    ).obstacles[0]
    assert obstacle.kind == "shoal"
    assert obstacle.name == "OpenStreetMap shoal way 9"


def test_an_extract_without_a_date_is_refused(tmp_path: Path) -> None:
    """Nothing says how old the shoreline is, so the answer cannot claim it."""
    path = tmp_path / "undated.osm"
    path.write_text(f"<osm>{_square()}</osm>", encoding="utf-8")
    with pytest.raises(ConstraintRefusal, match="names no retrieved_at date"):
        read_osm(path)


def test_a_date_without_a_zone_is_refused(tmp_path: Path) -> None:
    """A retrieval time without a zone is not a time."""
    path = tmp_path / "zoneless.osm"
    path.write_text(
        f"<!-- retrieved_at: 2026-12-08T00:00:00 -->\n<osm>{_square()}</osm>", encoding="utf-8"
    )
    with pytest.raises(ConstraintRefusal, match="carries no time zone"):
        read_osm(path)


def test_a_date_that_is_not_a_date_is_refused(tmp_path: Path) -> None:
    """A note that says something else is refused by value."""
    path = tmp_path / "bad-date.osm"
    path.write_text(f"<!-- retrieved_at: yesterday -->\n<osm>{_square()}</osm>", encoding="utf-8")
    with pytest.raises(ConstraintRefusal, match="is not an ISO-8601 timestamp"):
        read_osm(path)


def test_a_file_that_cannot_be_read_is_refused(tmp_path: Path) -> None:
    """A missing recording is named, not skipped."""
    with pytest.raises(ConstraintRefusal, match="could not be read"):
        read_osm(tmp_path / "gone.osm")


def test_a_body_that_is_not_xml_is_refused(tmp_path: Path) -> None:
    """An HTML error page saved as an extract is not a chart."""
    path = tmp_path / "bad.osm"
    path.write_text(f"{OSM_NOTE}\n<osm>", encoding="utf-8")
    with pytest.raises(ConstraintRefusal, match="is not XML"):
        read_osm(path)


def test_a_node_without_a_position_is_refused(tmp_path: Path) -> None:
    """Half a position is not a position."""
    body = '<node id="1" lat="10.0"/>' + _square()
    with pytest.raises(ConstraintRefusal, match="node without a position"):
        read_osm(_osm(tmp_path, body))


def test_an_open_coastline_way_is_refused_by_name(tmp_path: Path) -> None:
    """A way that is not closed cannot be an area, and guessing its closing edge is worse."""
    body = (
        '<node id="1" lat="10.0" lon="20.0"/><node id="2" lat="10.0" lon="20.01"/>'
        '<node id="3" lat="10.01" lon="20.01"/>'
        '<way id="42"><tag k="natural" v="coastline"/><nd ref="1"/><nd ref="2"/><nd ref="3"/></way>'
    )
    with pytest.raises(ConstraintRefusal, match="way 42 is tagged land but is not a closed ring"):
        read_osm(_osm(tmp_path, body))


def test_a_way_naming_a_node_the_extract_lacks_is_refused(tmp_path: Path) -> None:
    """A truncated recording is a refusal, not a polygon with a hole in it."""
    body = (
        '<node id="1" lat="10.0" lon="20.0"/>'
        '<way id="5"><tag k="natural" v="coastline"/>'
        '<nd ref="1"/><nd ref="2"/><nd ref="3"/><nd ref="1"/></way>'
    )
    with pytest.raises(ConstraintRefusal, match="names node 2"):
        read_osm(_osm(tmp_path, body))


def test_an_extract_with_nothing_the_check_tests_is_refused(tmp_path: Path) -> None:
    """A response with no area would read as clear water, so it is refused instead."""
    body = _square("3", '<tag k="seamark:type" v="cable_area"/>')
    with pytest.raises(ConstraintRefusal, match="holds no coastline, island or seamark area"):
        read_osm(_osm(tmp_path, body))


def test_a_shallow_depth_area_is_a_shoal_with_its_range(tmp_path: Path) -> None:
    """DEPARE under the threshold becomes a shoal naming the cell and the charted depths."""
    obstacle = read_noaa(_noaa(tmp_path / "enc.geojson", _collection([_feature()]))).obstacles[0]
    assert obstacle.kind == "shoal"
    assert obstacle.name == "NOAA ENC US5TESTA depth area 0-1.8 m"
    # The recorded coordinates are longitude first; the check takes latitude first.
    assert obstacle.ring[0] == (37.82, -122.43)


def test_a_deep_depth_area_is_not_an_obstacle(tmp_path: Path) -> None:
    """Water deeper than the threshold is not fenced, and a file with only it is refused."""
    deep = _feature(DRVAL1=18.2, DRVAL2=27.4)
    with pytest.raises(ConstraintRefusal, match="holds no shallow depth area"):
        read_noaa(_noaa(tmp_path / "deep.geojson", _collection([deep])))


def test_a_restricted_area_is_named_by_its_regulation(tmp_path: Path) -> None:
    """RESARE becomes a restricted area whose name carries the CFR the chart cites."""
    feature = _feature(OBJL=112, INFORM="Recreation Area", OBJNAM=None)
    obstacle = read_noaa(_noaa(tmp_path / "restricted.geojson", _collection([feature]))).obstacles[
        0
    ]
    assert obstacle.kind == "restricted"
    assert obstacle.name == "NOAA ENC US5TESTA restricted area: Recreation Area"


def test_a_restricted_area_without_a_name_says_so(tmp_path: Path) -> None:
    """An unnamed charted area is still an area, and the finding says it has no name."""
    feature = _feature(OBJL=112, INFORM=None, OBJNAM=None)
    obstacle = read_noaa(_noaa(tmp_path / "unnamed.geojson", _collection([feature]))).obstacles[0]
    assert obstacle.name.endswith("restricted area: unnamed")


def test_an_object_the_check_does_not_fence_is_skipped(tmp_path: Path) -> None:
    """Light, sounding and cable objects are chart furniture, not obstacles."""
    feature = _feature(OBJL=75)
    with pytest.raises(ConstraintRefusal, match="holds no shallow depth area"):
        read_noaa(_noaa(tmp_path / "other.geojson", _collection([feature])))


def test_a_source_string_names_every_cell_with_its_edition() -> None:
    """The answer must be able to say which chart, edition and scale it was checked against."""
    source = chart_data._noaa_source(
        {"US5TESTA": {"edition": 1, "update": 2, "compilation_scale": 12000}}
    )
    assert source == "NOAA ENC US5TESTA ed.1 upd.2 at 1:12,000 (public domain)"


def test_a_cell_with_no_edition_is_still_named() -> None:
    """A metadata entry that carries nothing is reported as unknown rather than dropped."""
    assert chart_data._noaa_source({"US5TESTA": "not an object"}) == (
        "NOAA ENC US5TESTA ed.? upd.? at 1:? (public domain)"
    )


@pytest.mark.parametrize(
    ("payload", "message"),
    [
        ({"type": "FeatureCollection"}, "has no metadata member"),
        (_collection([_feature()], source=""), "source must be a non-empty string"),
        (_collection([_feature()], licence=""), "licence must be a non-empty string"),
        (_collection([_feature()], retrieved_at=""), "retrieved_at must be a non-empty string"),
        (_collection([_feature()], retrieved_at="2026-12-08"), "carries no time zone"),
        (_collection([_feature()], retrieved_at="last week"), "is not an ISO-8601 timestamp"),
        (_collection([_feature()], cells={}), "cells must be a non-empty object"),
        (_collection([]), "features must be a non-empty list"),
        (_collection([_feature(DSNM="US5OTHER.000")]), "names cell 'US5OTHER'"),
        (_collection([{}]), "needs properties and a geometry"),
        (
            _collection([{"properties": {}, "geometry": {"type": "LineString"}}]),
            "is LineString, and only a Polygon or a MultiPolygon is tested",
        ),
        (
            _collection([{"properties": {}, "geometry": {"type": "Polygon"}}]),
            "has no polygon ring",
        ),
    ],
)
def test_a_recording_that_cannot_be_used_is_refused(
    tmp_path: Path, payload: dict[str, Any], message: str
) -> None:
    """Every field the answer depends on is checked, and the refusal names the one at fault."""
    path = _noaa(tmp_path / "enc.geojson", payload)
    with pytest.raises(ConstraintRefusal, match=message):
        read_noaa(path)


# A small square inside the feature's own square: the island a depth area is drawn around.
HOLE = [
    [-122.427, 37.823],
    [-122.423, 37.823],
    [-122.423, 37.827],
    [-122.427, 37.827],
    [-122.427, 37.823],
]


def test_a_polygon_keeps_its_hole_as_water(tmp_path: Path) -> None:
    """A hole is kept, and a position in it is outside the shoal (SCRUM-956)."""
    feature = _feature()
    feature["geometry"]["coordinates"].append(HOLE)
    obstacle = read_noaa(_noaa(tmp_path / "holed.geojson", _collection([feature]))).obstacles[0]

    assert len(obstacle.ring) == 5
    assert len(obstacle.holes) == 1
    assert len(obstacle.holes[0]) == 5
    assert obstacle.holes[0][0] == (37.823, -122.427)


def test_a_multi_polygon_is_one_obstacle_per_part(tmp_path: Path) -> None:
    """A second part is a second area, named as a part so a finding says which one (SCRUM-956)."""
    first = _feature()["geometry"]["coordinates"]
    far = [[-122.41, 37.82], [-122.40, 37.82], [-122.40, 37.83], [-122.41, 37.83]]
    second = [[*far, far[0]]]
    feature = _feature()
    feature["geometry"] = {"type": "MultiPolygon", "coordinates": [first, second]}

    obstacles = read_noaa(_noaa(tmp_path / "parts.geojson", _collection([feature]))).obstacles

    assert [obstacle.name for obstacle in obstacles] == [
        "NOAA ENC US5TESTA depth area 0-1.8 m part 1",
        "NOAA ENC US5TESTA depth area 0-1.8 m part 2",
    ]
    assert [obstacle.kind for obstacle in obstacles] == ["shoal", "shoal"]


def test_a_malformed_ring_is_refused_by_name(tmp_path: Path) -> None:
    """A ring too short to enclose an area is a refusal naming the ring, not a solid area."""
    feature = _feature()
    feature["geometry"]["coordinates"].append([[-122.425, 37.825], [-122.424, 37.825]])

    with pytest.raises(ConstraintRefusal, match="ring 2 needs at least four corners"):
        read_noaa(_noaa(tmp_path / "short.geojson", _collection([feature])))


def test_a_multi_polygon_with_no_part_is_refused_by_name(tmp_path: Path) -> None:
    """A `MultiPolygon` naming no part has no area to test, and the refusal says so."""
    feature = _feature()
    feature["geometry"] = {"type": "MultiPolygon", "coordinates": []}

    with pytest.raises(ConstraintRefusal, match="has no polygon part"):
        read_noaa(_noaa(tmp_path / "empty.geojson", _collection([feature])))


def test_a_corner_that_is_not_a_pair_is_refused_by_name(tmp_path: Path) -> None:
    """A coordinate that is not two numbers is refused where it is, not turned into a number."""
    feature = _feature()
    feature["geometry"]["coordinates"][0][0] = [-122.43, "37.82"]

    with pytest.raises(ConstraintRefusal, match="corner that is not a \[longitude, latitude\]"):
        read_noaa(_noaa(tmp_path / "word.geojson", _collection([feature])))


def test_a_file_that_is_not_json_or_not_an_object_is_refused(tmp_path: Path) -> None:
    """A truncated download and a JSON list are both named."""
    not_json = tmp_path / "bad.geojson"
    not_json.write_text("{", encoding="utf-8")
    with pytest.raises(ConstraintRefusal, match="is not JSON"):
        read_noaa(not_json)

    not_object = tmp_path / "list.geojson"
    not_object.write_text("[]", encoding="utf-8")
    with pytest.raises(ConstraintRefusal, match="is not a GeoJSON object"):
        read_noaa(not_object)

    with pytest.raises(ConstraintRefusal, match="could not be read"):
        read_noaa(tmp_path / "gone.geojson")


def test_a_feature_that_is_not_an_object_is_refused(tmp_path: Path) -> None:
    """A feature list with a string in it is a broken recording."""
    with pytest.raises(ConstraintRefusal, match="is not a GeoJSON feature"):
        read_noaa(_noaa(tmp_path / "string.geojson", _collection(["nope"])))


def test_combine_merges_the_sources_and_keeps_the_oldest_date(
    tmp_path: Path,
) -> None:
    """Two sources are one set, named together, dated by the stalest copy."""
    older = ObstacleSet(
        source="older",
        retrieved_at=chart_data._moment("2026-12-01T00:00:00Z", where="test"),
        obstacles=read_osm(_osm(tmp_path, _square())).obstacles,
    )
    newer = read_noaa(_noaa(tmp_path / "enc.geojson", _collection([_feature()])))

    merged = combine([older, None, newer])

    assert merged is not None
    assert merged.source == "older and " + newer.source
    assert merged.retrieved_at == older.retrieved_at
    assert len(merged.obstacles) == 2
    assert combine([older]) is older
    assert combine([]) is None
    assert combine([None]) is None


def test_a_hidden_file_beside_the_data_is_ignored(tmp_path: Path) -> None:
    """An editor's swap file is not chart data, and must not stop a load."""
    (tmp_path / ".venue.osm.swp").write_text("junk", encoding="utf-8")
    assert load(tmp_path) is None


def test_a_broken_recording_makes_the_set_unavailable(tmp_path: Path) -> None:
    """`/health` asks one question, and a file that cannot be parsed answers it with `False`."""
    (tmp_path / "broken.geojson").write_text("{", encoding="utf-8")
    assert chart_data.available(tmp_path) is False


def test_an_osm_restricted_area_is_restricted(tmp_path: Path) -> None:
    """The seamark tag for a restricted area is the third kind the check understands."""
    obstacle = read_osm(
        _osm(tmp_path, _square("11", '<tag k="seamark:type" v="restricted_area"/>'))
    ).obstacles[0]
    assert obstacle.kind == "restricted"
