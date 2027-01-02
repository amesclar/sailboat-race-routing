"""The San Juan fixture course: its marks, and the water its chords cross (SCRUM-1085).

The course's own description, the manifest and `docs/test-data.md` say every chord between two marks
is clear of land and of water a J/120 needs. That was false: the second leg crossed Salmon Bank and
the third crossed the south end of San Juan Island, so the course could not be planned from the page
as drawn. These tests hold the claim to the two grids the image ships, and hold the plan's marks to
the course file, so neither can drift away from the other again.
"""

from __future__ import annotations

import json
import math
from collections.abc import Iterator
from pathlib import Path
from xml.etree import ElementTree

from app import depth_mask, land_mask
from app.class_tables import J120
from app.geo import distance_nm
from app.route_geometry import LAND_SAMPLE_NM

ROOT = Path(__file__).resolve().parents[3]
COURSE = ROOT / "fixtures" / "data" / "courses" / "san-juan-offshore.gpx"
PLAN = ROOT / "fixtures" / "data" / "plans" / "san-juan-1025.json"
NS = {"gpx": "http://www.topografix.com/GPX/1/1"}


def _course_marks() -> list[tuple[str, float, float]]:
    """The route points the course file holds, in order."""
    route = ElementTree.parse(COURSE).getroot().find("gpx:rte", NS)
    assert route is not None, f"{COURSE} holds no route"
    return [
        (point.findtext("gpx:name", "", NS), float(point.attrib["lat"]), float(point.attrib["lon"]))
        for point in route.findall("gpx:rtept", NS)
    ]


def _plan_marks() -> list[tuple[str, float, float]]:
    """The marks the saved plan carries."""
    body = json.loads(PLAN.read_text())
    return [(mark["name"], mark["latitude"], mark["longitude"]) for mark in body["course"]["marks"]]


def _path(
    from_mark: tuple[str, float, float], to_mark: tuple[str, float, float]
) -> Iterator[tuple[float, float]]:
    """Every point along a chord, sampled the way the router samples a step."""
    length = distance_nm((from_mark[1], from_mark[2]), (to_mark[1], to_mark[2]))
    steps = max(1, math.ceil(length / LAND_SAMPLE_NM))
    for index in range(steps + 1):
        share = index / steps
        yield (
            from_mark[1] + (to_mark[1] - from_mark[1]) * share,
            from_mark[2] + (to_mark[2] - from_mark[2]) * share,
        )


def test_the_plan_and_the_course_name_the_same_marks() -> None:
    """One course, one list of marks: the loader and the GPX import cannot disagree."""
    marks = _course_marks()
    assert marks == _plan_marks()
    assert len(marks) == 4
    positions = [mark["position"] for mark in json.loads(PLAN.read_text())["course"]["marks"]]
    assert positions == list(range(len(marks)))


def test_every_mark_is_water_the_boat_can_float_in() -> None:
    """A mark in six metres of water is not a mark a J/120 can round."""
    depth = depth_mask.load_all(draft_m=J120.draft_m)
    land = land_mask.load()
    assert depth is not None and land is not None
    for name, latitude, longitude in _course_marks():
        assert not land.is_land(latitude, longitude), f"{name} is on land"
        recorded = depth.shallow(latitude, longitude)
        assert recorded is not None, f"{name} has no recorded depth"
        assert recorded >= depth.required_m, f"{name} sits in {recorded} m of water"


def test_every_chord_is_clear_of_land_and_of_water_the_draft_needs() -> None:
    """The claim the description makes, held against the grids it names."""
    depth = depth_mask.load_all(draft_m=J120.draft_m)
    land = land_mask.load()
    assert depth is not None and land is not None
    marks = _course_marks()
    for from_mark, to_mark in zip(marks, marks[1:], strict=False):
        for latitude, longitude in _path(from_mark, to_mark):
            where = f"{from_mark[0]} -> {to_mark[0]} at {latitude:.4f}, {longitude:.4f}"
            assert not land.is_land(latitude, longitude), f"{where} crosses land"
            recorded = depth.shallow(latitude, longitude)
            assert recorded is not None, f"{where} has no recorded depth"
            assert recorded >= depth.required_m, (
                f"{where} crosses {recorded} m; a draft of {depth.draft_m:g} m needs "
                f"{depth.required_m:g} m"
            )


RTC_DIR = ROOT / "fixtures" / "data" / "courses" / "round-the-county-2026"


def test_every_round_the_county_mark_is_in_water() -> None:
    """The four Round the County files hold no mark on a land cell of the shipped grid (SCRUM-1395)."""
    land = land_mask.load()
    assert land is not None
    files = sorted(RTC_DIR.glob("*.gpx"))
    assert [path.name for path in files] == [
        "day-1-long.gpx",
        "day-1-short.gpx",
        "day-2-long.gpx",
        "day-2-short.gpx",
    ]
    for path in files:
        route = ElementTree.parse(path).getroot().find("gpx:rte", NS)
        assert route is not None, f"{path} holds no route"
        for point in route.findall("gpx:rtept", NS):
            name = point.findtext("gpx:name", "", NS)
            where = f"{path.name}: {name}"
            assert not land.is_land(float(point.attrib["lat"]), float(point.attrib["lon"])), (
                f"{where} is on land"
            )


def test_the_legs_run_south_east_and_north() -> None:
    """The course's shape is what makes a plan change sail at two marks."""
    marks = _course_marks()
    assert [round(mark[1], 4) for mark in marks] == [48.455, 48.42, 48.42, 48.48]
    assert marks[1][2] < marks[2][2], "the second leg runs east"
