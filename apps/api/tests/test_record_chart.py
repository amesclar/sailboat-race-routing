"""The chart recorder: the query, the pages, the catalogue and the file it writes (SCRUM-957)."""

from __future__ import annotations

import json
import urllib.error
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from app import chart_recording
from app.chart_recording import (
    BOXES,
    CATALOG,
    LICENCE,
    SOURCE,
    Box,
    Cell,
    RecordingFailed,
    catalog,
    cells_of,
    fetch,
    query_url,
    record,
    recording,
    write,
)

BOX = Box("test-box", -122.7, 48.4, -122.6, 48.5)
RETRIEVED = datetime(2026, 12, 10, 5, 30, tzinfo=UTC)

CATALOG_XML = b"""<?xml version="1.0" encoding="UTF-8"?>
<EncProductCatalog>
  <cell>
    <name>US5TESTA</name>
    <cscale>12000</cscale>
    <edtn>1</edtn>
    <updn>2</updn>
  </cell>
  <cell>
    <name>US5TESTB</name>
    <cscale>not a scale</cscale>
    <edtn>3</edtn>
    <updn>0</updn>
  </cell>
</EncProductCatalog>
"""


def _feature(cell: str = "US5TESTA", *, ring: list[list[float]] | None = None) -> dict[str, Any]:
    """One recorded feature: a small square from the cell the test names."""
    corners = ring or [[-122.65, 48.45], [-122.64, 48.45], [-122.64, 48.46], [-122.65, 48.46]]
    return {
        "type": "Feature",
        "geometry": {"type": "Polygon", "coordinates": [[*corners, corners[0]]]},
        "properties": {"OBJL": 42, "DRVAL1": 0.0, "DSNM": f"{cell}.000"},
    }


def _answer(features: list[Any]) -> bytes:
    return json.dumps({"type": "FeatureCollection", "features": features}).encode()


def _opener(answers: dict[str, bytes]) -> Callable[[str, float], bytes]:
    """An opener that answers by URL prefix, and records what was asked for."""
    asked: list[str] = []

    def open_url(url: str, timeout: float) -> bytes:
        asked.append(url)
        for prefix, body in answers.items():
            if url.startswith(prefix):
                return body
        raise AssertionError(f"nothing answers {url}")

    open_url.asked = asked  # type: ignore[attr-defined]
    return open_url


def test_a_query_names_the_layer_the_filter_and_the_box() -> None:
    """The URL is the one the README documents: filter, extent, fields, page and format."""
    url = query_url("227", "DRVAL1 < 5", "OBJL,DRVAL1", BOX, offset=1_000)

    assert url.startswith(f"{chart_recording.SERVICE}/227/query?")
    assert "where=DRVAL1%20<%205" in url
    assert "geometry=-122.7,48.4,-122.6,48.5" in url
    assert "outFields=OBJL,DRVAL1" in url
    assert "resultOffset=1000" in url
    assert "f=geojson" in url


def test_a_fetch_pages_each_layer_until_a_short_answer() -> None:
    """A full page asks for the next one, and both layers are kept in the order they are read."""
    answers = [
        _answer([_feature() for _ in range(chart_recording.PAGE)]),
        _answer([_feature()]),
        _answer([_feature()]),
    ]
    asked: list[str] = []

    def open_url(url: str, timeout: float) -> bytes:
        asked.append(url)
        return answers[len(asked) - 1]

    features = fetch(BOX, opener=open_url)

    assert len(features) == chart_recording.PAGE + 2
    assert "resultOffset=1000" in asked[1]
    assert "/197/query?" in asked[2]


def test_a_box_with_nothing_recorded_is_refused_by_name() -> None:
    """An empty answer is a refusal, because a recording with no features reads as clear water."""
    with pytest.raises(RecordingFailed, match="holds nothing for test-box"):
        fetch(BOX, opener=_opener({chart_recording.SERVICE: _answer([])}))


def test_a_document_that_is_not_a_feature_list_is_refused() -> None:
    """A GeoJSON answer without features is not a recording, and says so."""
    with pytest.raises(RecordingFailed, match="without a feature list"):
        fetch(BOX, opener=_opener({chart_recording.SERVICE: b'{"type": "FeatureCollection"}'}))


def test_a_service_error_is_a_refusal_naming_the_reason() -> None:
    """The service's own error member is quoted, and a blank one still refuses."""
    body = json.dumps({"error": {"message": "Failed to execute query."}}).encode()
    with pytest.raises(RecordingFailed, match="Failed to execute query."):
        fetch(BOX, opener=_opener({chart_recording.SERVICE: body}))

    blank = json.dumps({"error": "no"}).encode()
    with pytest.raises(RecordingFailed, match="no reason given"):
        fetch(BOX, opener=_opener({chart_recording.SERVICE: blank}))


def test_an_answer_that_is_not_json_is_refused() -> None:
    """An HTML error page is not a recording, and the refusal says what arrived."""
    with pytest.raises(RecordingFailed, match="not GeoJSON"):
        fetch(BOX, opener=_opener({chart_recording.SERVICE: b"<html>"}))

    with pytest.raises(RecordingFailed, match="not GeoJSON"):
        fetch(BOX, opener=_opener({chart_recording.SERVICE: b"[1, 2]"}))


def test_an_http_error_and_a_deadline_are_refusals() -> None:
    """A code the service answered with is quoted, and a deadline names the seconds."""

    def refuses(url: str, timeout: float) -> bytes:
        raise urllib.error.HTTPError(url, 503, "unavailable", None, None)  # type: ignore[arg-type]

    with pytest.raises(RecordingFailed, match="answered 503"):
        fetch(BOX, opener=refuses)

    def times_out(url: str, timeout: float) -> bytes:
        raise TimeoutError

    with pytest.raises(RecordingFailed, match="did not answer within 90 s"):
        fetch(BOX, opener=times_out)


def test_a_feature_that_is_not_an_object_is_dropped() -> None:
    """A page holds features; anything else in the list is not one, and is not parsed."""

    def open_url(url: str, timeout: float) -> bytes:
        if "/227/" in url:
            return _answer(["not a feature", _feature()])
        return _answer([])

    assert fetch(BOX, opener=open_url) == [_feature()]


def test_cells_are_named_without_their_suffix() -> None:
    """`US5TESTA.000` is cell `US5TESTA`, and a feature with no cell name names none."""
    assert cells_of([_feature("US5TESTA"), _feature("US5TESTB")]) == {"US5TESTA", "US5TESTB"}
    assert cells_of([{"properties": {"DSNM": ".000"}}, {"properties": "no"}]) == set()


def test_the_catalogue_gives_the_edition_and_the_scale() -> None:
    """A row carries its edition, update and scale, and an unreadable scale is left out."""
    rows = catalog(CATALOG_XML, ["US5TESTA", "US5TESTB"])

    assert rows["US5TESTA"].as_metadata() == {
        "edition": "1",
        "update": "2",
        "compilation_scale": 12_000,
    }
    assert rows["US5TESTB"].as_metadata() == {"edition": "3", "update": "0"}


def test_a_cell_the_catalogue_does_not_row_is_kept_as_unknown() -> None:
    """A withdrawn cell is still quoted by the recording, with `?` where the edition would be."""
    rows = catalog(CATALOG_XML, ["US5GONE"])

    assert rows["US5GONE"] == Cell(name="US5GONE", edition="?", update="?", compilation_scale=None)
    assert rows["US5GONE"].as_metadata() == {"edition": "?", "update": "?"}


def test_a_catalogue_that_is_not_xml_is_refused() -> None:
    """The catalogue is XML; anything else is a refusal naming the parse."""
    with pytest.raises(RecordingFailed, match="catalogue is not XML"):
        catalog(b"<cells>", ["US5TESTA"])


def test_a_recording_carries_its_metadata_and_its_cells() -> None:
    """The file names the service, the licence, the day, the box and every cell it quotes."""
    payload = recording(
        BOX, [_feature()], catalog(CATALOG_XML, ["US5TESTA"]), retrieved_at=RETRIEVED
    )

    metadata = payload["metadata"]
    assert metadata["source"] == SOURCE
    assert metadata["licence"] == LICENCE
    assert metadata["retrieved_at"] == "2026-12-10T05:30:00Z"
    assert metadata["box"] == {
        "name": "test-box",
        "west": -122.7,
        "south": 48.4,
        "east": -122.6,
        "north": 48.5,
    }
    assert metadata["cells"] == {
        "US5TESTA": {"edition": "1", "update": "2", "compilation_scale": 12_000}
    }
    assert payload["features"][0]["geometry"]["coordinates"][0][0] == [-122.65, 48.45]


def test_a_recording_that_cannot_name_a_cell_is_refused() -> None:
    """A feature from a cell with no row leaves the copy unable to say which chart it quotes."""
    with pytest.raises(RecordingFailed, match="no row for \\['US5TESTA'\\]"):
        recording(BOX, [_feature()], {}, retrieved_at=RETRIEVED)


def test_corners_are_rounded_and_a_repeat_is_dropped() -> None:
    """A corner is cut to seven decimals, and the second of two equal corners is not kept."""
    payload = recording(
        BOX,
        [_feature(ring=[[-122.65432109, 48.451], [-122.65432109, 48.451], [-122.64, 48.46]])],
        catalog(CATALOG_XML, ["US5TESTA"]),
        retrieved_at=RETRIEVED,
    )

    ring = payload["features"][0]["geometry"]["coordinates"][0]
    assert ring == [[-122.6543211, 48.451], [-122.64, 48.46], [-122.6543211, 48.451]]


def test_a_geometry_the_recorder_does_not_round_is_kept_as_it_arrived() -> None:
    """Only a polygon ring is rounded; a line or a corner that is not a pair is passed through."""
    line = {
        "type": "Feature",
        "geometry": {"type": "LineString", "coordinates": []},
        "properties": {},
    }
    odd = {
        "type": "Feature",
        "geometry": {"type": "Polygon", "coordinates": ["no", [[1, 2], "x"]]},
        "properties": {},
    }

    payload = recording(BOX, [line, odd], catalog(CATALOG_XML, []), retrieved_at=RETRIEVED)

    assert payload["features"][0] == line
    assert payload["features"][1]["geometry"]["coordinates"] == [[], [[1.0, 2.0]]]


def test_a_recorded_file_is_one_line_and_reads_back(tmp_path: Path) -> None:
    """The writer keeps the file compact, so a diff of a recording stays a diff of data."""
    path = write(tmp_path / "box.geojson", {"type": "FeatureCollection", "features": []})

    assert path.read_text().count("\n") == 0
    assert json.loads(path.read_text())["features"] == []


def test_record_fetches_the_box_the_catalogue_and_writes_the_file(tmp_path: Path) -> None:
    """One call does the three steps: the features, the cell rows and the committed file."""
    opener = _opener({chart_recording.SERVICE: _answer([_feature()]), CATALOG: CATALOG_XML})

    path = record(BOX, directory=tmp_path, opener=opener, retrieved_at=RETRIEVED)

    assert path.name == "noaa-enc-test-box.geojson"
    payload = json.loads(path.read_text())
    assert payload["metadata"]["cells"] == {
        "US5TESTA": {"edition": "1", "update": "2", "compilation_scale": 12_000}
    }
    assert payload["metadata"]["retrieved_at"] == "2026-12-10T05:30:00Z"


def test_the_three_raced_boxes_are_named_and_bounded() -> None:
    """The boxes name the water they cover, west then south then east then north."""
    assert [box.name for box in BOXES] == ["deception-wasp", "cattle-pass", "admiralty-inlet"]
    for box in BOXES:
        assert box.west < box.east and box.south < box.north
        assert box.filename == f"noaa-enc-{box.name}.geojson"
