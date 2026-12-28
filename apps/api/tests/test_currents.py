"""The recorded station table and the depth bin a boat reads (SCRUM-958).

The table is committed data, so these tests check what it holds and that a table which is not one is
refused by name — the same rule the chart and depth recordings follow.
"""

from __future__ import annotations

import json
from pathlib import Path
from xml.etree import ElementTree

import pytest

from app import currents
from app.geo import distance_nm

TABLE = currents.load()


def _document(**overrides: object) -> dict[str, object]:
    """A minimal valid table, so one field can be broken at a time."""
    document: dict[str, object] = {
        "source": "a test",
        "licence": "public domain",
        "retrieved_at": "2026-12-10T00:00:00Z",
        "stations": [
            {
                "id": "PUG9999",
                "name": "A test station",
                "latitude": 48.4,
                "longitude": -122.6,
                "bins": [[2, 10.0], [1, 20.0]],
            }
        ],
    }
    document.update(overrides)
    return document


def _write(tmp_path: Path, document: object, name: str = "stations.json") -> str:
    path = tmp_path / name
    path.write_text(json.dumps(document))
    return str(path)


def test_the_table_holds_the_passes_the_reference_races_sail() -> None:
    ids = [station.id for station in TABLE.stations]
    assert ids[:3] == ["PUG1701", "PUG1721", "PUG1742"]
    assert "PUG1703" in ids and "PUG1718" in ids
    assert {"PUG1625", "PUG1726", "PUG1741"} <= set(ids)
    assert TABLE.stations[0].name == "Deception Pass (Narrows)"
    assert TABLE.retrieved_at.year == 2026
    assert "public domain" in TABLE.licence
    assert "CO-OPS" in TABLE.source


def test_a_station_is_found_by_id_and_an_unknown_one_is_refused() -> None:
    station = TABLE.station("PUG1721")
    assert station.name == "Wasp Passage narrows"
    assert station.bin_for(None) == currents.Bin(17, 3.35)
    with pytest.raises(ValueError, match="is not a recorded current station"):
        TABLE.station("PUG0000")


def test_a_bin_is_the_published_depth_nearest_the_draft() -> None:
    deception = TABLE.station("PUG1701")
    # CO-OPS publishes three bins here, 5.36 m to 20.36 m; a keel boat reads the shallowest.
    assert deception.bin_for(None) == currents.Bin(33, 5.36)
    assert deception.bin_for(1.4) == currents.Bin(33, 5.36)
    assert deception.bin_for(37.0) == currents.Bin(18, 20.36)
    # A draft below the shallowest published depth reads that one rather than a deeper bin.
    wasp = TABLE.station("PUG1721")
    assert wasp.bin_for(1.0) == currents.Bin(17, 3.35)
    assert wasp.bin_for(10.0) == currents.Bin(11, 9.33)


def test_the_table_lists_only_the_bins_the_service_publishes() -> None:
    """SCRUM-969: a bin CO-OPS does not serve is refused at fetch time, so it is not offered."""
    published = {
        "PUG1701": [18, 24, 33],
        "PUG1721": [2, 11, 17],
        "PUG1742": [15, 18, 21],
        "PUG1703": [13, 16, 17],
        "PUG1743": [14, 19, 22],
        "PUG1717": [28, 31, 35],
        "PUG1718": [29, 34, 36],
        "PUG1724": [27, 29, 31],
        "PUG1605": [20, 30, 40],
        "PUG1607": [1, 29, 33],
        "PUG1610": [17, 32, 33],
        "PUG1612": [1, 6, 10],
        "PUG1625": [15, 34, 45],
        "PUG1626": [7, 15, 20],
        "PUG1627": [5, 11, 17],
        "PUG1707": [6, 17, 28],
        "PUG1708": [10, 14, 16],
        "PUG1710": [3, 8, 14],
        "PUG1726": [11, 29, 35],
        "PUG1741": [5, 24, 27],
    }
    for station in TABLE.stations:
        assert [bin_.number for bin_ in station.bins] == published[station.id], station.id


def test_every_mark_of_the_round_whidbey_and_byc_courses_is_within_20_nm() -> None:
    """SCRUM-1369: the recorded stations reach every mark of those 14 courses."""
    root = Path(__file__).resolve().parents[3]
    courses = sorted((root / "fixtures/data/courses/round-whidbey-2026").glob("*.gpx"))
    courses += sorted((root / "fixtures/data/courses/byc-long-distance-2026").glob("*.gpx"))
    assert len(courses) == 14
    namespace = {"g": "http://www.topografix.com/GPX/1/1"}
    for course in courses:
        points = ElementTree.parse(course).getroot().findall(".//g:rtept", namespace)
        assert points, course.name
        for point in points:
            latitude = float(point.get("lat", ""))
            longitude = float(point.get("lon", ""))
            nearest = min(
                distance_nm((latitude, longitude), (station.latitude, station.longitude))
                for station in TABLE.stations
            )
            assert nearest <= 20.0, (
                f"{course.name}: mark at {latitude}, {longitude} is {nearest:.1f} nm"
            )


def test_a_table_that_is_not_one_is_refused_by_name(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="no current station table at"):
        currents.load(str(tmp_path / "missing.json"))


def test_a_file_that_is_not_json_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "stations.json"
    path.write_text("{not json")
    with pytest.raises(ValueError, match="is not JSON"):
        currents.load(str(path))


@pytest.mark.parametrize(
    ("document", "message"),
    [
        ([], "is not an object"),
        (_document(retrieved_at="yesterday"), "is not a UTC timestamp"),
        (_document(source=""), "is not text"),
        (_document(stations=[]), "names no stations"),
        (_document(stations=[5]), "is not an object"),
        (
            _document(stations=[{"id": "X", "name": "n", "latitude": 1, "longitude": 2}]),
            "publishes no depth bins",
        ),
        (
            _document(
                stations=[
                    {"id": "X", "name": "n", "latitude": 1, "longitude": 2, "bins": [[1, 2, 3]]}
                ]
            ),
            "is not a pair",
        ),
        (
            _document(
                stations=[{"id": "X", "name": "n", "latitude": 1, "longitude": 2, "bins": [[1, 0]]}]
            ),
            "publishes a depth of 0.0 m",
        ),
    ],
)
def test_a_broken_table_is_refused_by_name(tmp_path: Path, document: object, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        currents.load(_write(tmp_path, document))


def test_a_bin_number_that_is_not_a_number_is_refused(tmp_path: Path) -> None:
    document = _document(
        stations=[{"id": "X", "name": "n", "latitude": 1, "longitude": 2, "bins": [["deep", 4.0]]}]
    )
    with pytest.raises(ValueError, match="is not a number"):
        currents.load(_write(tmp_path, document))
