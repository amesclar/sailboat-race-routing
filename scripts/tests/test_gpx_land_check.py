"""The local GPX land check and its --fix mode (SCRUM-1394).

Every test uses the shipped GLOBE 1 km land grid, because the check is about what that grid says.
The GPX files are written into a temporary folder; the real fixture files are only read.
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "gpx-land-check.py"


def _load():
    spec = importlib.util.spec_from_file_location("gpx_land_check", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["gpx_land_check"] = module
    spec.loader.exec_module(module)
    return module


gpx_land_check = _load()

# One mark in open water south of the San Juan Islands, and one inside Lopez Island.
WATER = (48.4200, -122.9600)
LAND = (48.4789, -122.8919)


def _gpx(marks: list[tuple[str, float, float]]) -> str:
    """A GPX 1.1 route whose marks are named points."""
    points = "\n".join(
        f'    <rtept lat="{latitude:.4f}" lon="{longitude:.4f}"><name>{name}</name></rtept>'
        for name, latitude, longitude in marks
    )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<gpx version="1.1" creator="test" xmlns="http://www.topografix.com/GPX/1/1">\n'
        "  <rte>\n"
        f"{points}\n"
        "  </rte>\n"
        "</gpx>\n"
    )


class Base(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = Path(tempfile.mkdtemp(prefix="gpx-land-check-"))
        self.addCleanup(self._cleanup)

    def _cleanup(self) -> None:
        for item in sorted(self.directory.rglob("*"), reverse=True):
            item.unlink() if item.is_file() else item.rmdir()
        self.directory.rmdir()

    def write(self, name: str, text: str) -> Path:
        path = self.directory / name
        path.write_text(text, encoding="utf-8")
        return path

    def run_tool(self, *args: str) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = gpx_land_check.main(list(args))
        return code, out.getvalue(), err.getvalue()


class CheckMode(Base):
    def test_a_water_file_passes(self) -> None:
        path = self.write("water.gpx", _gpx([("Start", *WATER)]))
        code, out, _ = self.run_tool(str(path))
        self.assertEqual(code, 0)
        self.assertIn("water.gpx: 1 marks, 0 on land, PASS", out)

    def test_a_land_mark_fails_and_names_the_mark_grid_and_position(self) -> None:
        path = self.write("land.gpx", _gpx([("Start", *WATER), ("Lopez Island", *LAND)]))
        code, out, _ = self.run_tool(str(path))
        self.assertEqual(code, 1)
        self.assertIn("land.gpx: 2 marks, 1 on land, FAIL", out)
        self.assertIn("Lopez Island (rtept) 48.4789, -122.8919", out)
        self.assertIn("GLOBE v1.0 1 km land/sea grid", out)
        self.assertNotIn("Start (", out)

    def test_every_wpt_and_trkpt_is_checked_too(self) -> None:
        text = (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<gpx version="1.1" creator="test" xmlns="http://www.topografix.com/GPX/1/1">\n'
            f'  <wpt lat="{LAND[0]}" lon="{LAND[1]}"><name>Waypoint</name></wpt>\n'
            "  <trk><trkseg>\n"
            f'    <trkpt lat="{WATER[0]}" lon="{WATER[1]}"/>\n'
            f'    <trkpt lat="{LAND[0]}" lon="{LAND[1]}"/>\n'
            "  </trkseg></trk>\n"
            "</gpx>\n"
        )
        path = self.write("all.gpx", text)
        code, out, _ = self.run_tool(str(path))
        self.assertEqual(code, 1)
        self.assertIn("all.gpx: 3 marks, 2 on land, FAIL", out)
        self.assertIn("Waypoint (wpt)", out)
        self.assertIn("(unnamed) (trkpt)", out)

    def test_multiple_files_and_a_glob_are_summarised_each(self) -> None:
        self.write("a-water.gpx", _gpx([("Start", *WATER)]))
        self.write("b-land.gpx", _gpx([("Lopez Island", *LAND)]))
        code, out, _ = self.run_tool(str(self.directory / "*.gpx"))
        self.assertEqual(code, 1)
        self.assertIn("a-water.gpx: 1 marks, 0 on land, PASS", out)
        self.assertIn("b-land.gpx: 1 marks, 1 on land, FAIL", out)

    def test_a_missing_file_or_glob_is_a_failure(self) -> None:
        code, _, err = self.run_tool(str(self.directory / "missing.gpx"))
        self.assertEqual(code, 1)
        self.assertIn("no file matches", err)

    def test_a_broken_xml_file_is_a_failure(self) -> None:
        path = self.write("broken.gpx", "<gpx><rte>\n")
        code, _, err = self.run_tool(str(path))
        self.assertEqual(code, 1)
        self.assertIn("broken.gpx: cannot be read", err)


class FixMode(Base):
    def test_fix_moves_the_mark_to_water_and_keeps_the_input(self) -> None:
        path = self.write("land.gpx", _gpx([("Start", *WATER), ("Lopez Island", *LAND)]))
        original = path.read_text(encoding="utf-8")
        code, out, _ = self.run_tool("--fix", str(path))
        self.assertEqual(code, 0)
        self.assertEqual(path.read_text(encoding="utf-8"), original)
        fixed = self.directory / "land.fixed.gpx"
        self.assertTrue(fixed.is_file())
        self.assertIn("land.gpx: 2 marks, 1 on land, FAIL", out)
        self.assertIn("land.fixed.gpx: 2 marks, 0 on land, PASS", out)
        self.assertIn("moved Lopez Island (rtept): 48.4789, -122.8919 ->", out)
        self.assertRegex(out, r"-> 48\.\d{4}, -122\.\d{4}, \d+ m")
        root = ET.parse(fixed).getroot()
        points = root.findall(".//{http://www.topografix.com/GPX/1/1}rtept")
        latitude = float(points[1].attrib["lat"])
        longitude = float(points[1].attrib["lon"])
        self.assertFalse(gpx_land_check.land_mask.load().is_land(latitude, longitude))
        self.assertEqual(points[0].attrib["lat"], "48.4200")

    def test_out_writes_into_the_named_folder(self) -> None:
        path = self.write("land.gpx", _gpx([("Lopez Island", *LAND)]))
        target = self.directory / "fixed"
        code, out, _ = self.run_tool("--fix", "--out", str(target), str(path))
        self.assertEqual(code, 0)
        self.assertTrue((target / "land.fixed.gpx").is_file())
        self.assertFalse((self.directory / "land.fixed.gpx").exists())
        self.assertIn("land.fixed.gpx: 1 marks, 0 on land, PASS", out)

    def test_a_water_file_writes_no_new_file(self) -> None:
        path = self.write("water.gpx", _gpx([("Start", *WATER)]))
        code, _, _ = self.run_tool("--fix", str(path))
        self.assertEqual(code, 0)
        self.assertFalse((self.directory / "water.fixed.gpx").exists())

    def test_the_fixed_file_keeps_every_other_tag(self) -> None:
        text = (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<gpx version="1.1" creator="test" xmlns="http://www.topografix.com/GPX/1/1"'
            ' xmlns:ext="http://example.com/ext">\n'
            "  <metadata><name>Course</name><desc>A test course</desc></metadata>\n"
            f'  <wpt lat="{LAND[0]}" lon="{LAND[1]}"><name>Waypoint</name>'
            "<desc>Round the island</desc><ext:note>keep me</ext:note></wpt>\n"
            "  <rte><name>Route</name>\n"
            f'    <rtept lat="{LAND[0]}" lon="{LAND[1]}"><name>Mark</name></rtept>\n'
            f'    <rtept lat="{WATER[0]}" lon="{WATER[1]}"><name>Next</name></rtept>\n'
            "  </rte>\n"
            "  <trk><name>Track</name><trkseg>\n"
            f'    <trkpt lat="{WATER[0]}" lon="{WATER[1]}"><ele>3.5</ele></trkpt>\n'
            "  </trkseg></trk>\n"
            "</gpx>\n"
        )
        path = self.write("mixed.gpx", text)
        code, _, _ = self.run_tool("--fix", str(path))
        self.assertEqual(code, 0)
        root = ET.parse(self.directory / "mixed.fixed.gpx").getroot()
        ns = {"g": "http://www.topografix.com/GPX/1/1", "ext": "http://example.com/ext"}
        self.assertEqual(root.findtext("g:metadata/g:name", namespaces=ns), "Course")
        self.assertEqual(root.findtext("g:metadata/g:desc", namespaces=ns), "A test course")
        waypoint = root.find("g:wpt", ns)
        self.assertIsNotNone(waypoint)
        self.assertEqual(waypoint.findtext("g:name", namespaces=ns), "Waypoint")
        self.assertEqual(waypoint.findtext("g:desc", namespaces=ns), "Round the island")
        self.assertEqual(waypoint.findtext("ext:note", namespaces=ns), "keep me")
        self.assertEqual(root.findtext("g:rte/g:name", namespaces=ns), "Route")
        self.assertEqual(len(root.findall("g:rte/g:rtept", ns)), 2)
        self.assertEqual(root.findtext("g:trk/g:name", namespaces=ns), "Track")
        self.assertEqual(root.findtext("g:trk/g:trkseg/g:trkpt/g:ele", namespaces=ns), "3.5")
        self.assertEqual(root.findtext("g:rte/g:rtept/g:name", namespaces=ns), "Mark")

    def test_an_input_named_fixed_is_never_overwritten(self) -> None:
        path = self.write("same.fixed.gpx", _gpx([("Lopez Island", *LAND)]))
        original = path.read_text(encoding="utf-8")
        code, out, _ = self.run_tool("--fix", str(path))
        self.assertEqual(code, 0)
        self.assertEqual(path.read_text(encoding="utf-8"), original)
        self.assertTrue((self.directory / "same.fixed.fixed.gpx").is_file())
        self.assertIn("same.fixed.fixed.gpx: 1 marks, 0 on land, PASS", out)

    def test_no_water_cell_nearby_is_a_failure(self) -> None:
        # Deep inside a continent: every cell within 60 km is land, so there is no open-water cell.
        path = self.write("dry.gpx", _gpx([("Dry", 45.0, -100.0)]))
        code, _, err = self.run_tool("--fix", str(path))
        self.assertEqual(code, 1)
        self.assertIn("no water cell found", err)
        self.assertFalse((self.directory / "dry.fixed.gpx").exists())

    def test_out_without_fix_is_a_usage_error(self) -> None:
        path = self.write("water.gpx", _gpx([("Start", *WATER)]))
        _, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stderr(err), self.assertRaises(SystemExit) as caught:
            gpx_land_check.main(["--out", str(self.directory), str(path)])
        self.assertEqual(caught.exception.code, 2)
        self.assertIn("--out needs --fix", err.getvalue())

    def test_the_nearest_water_cell_is_water_in_all_eight_neighbours(self) -> None:
        grid = gpx_land_check.land_mask.load()
        self.assertIsNotNone(grid)
        latitude, longitude = gpx_land_check.nearest_water_cell(*LAND, grid)
        row, column = gpx_land_check._cell_of(latitude, longitude)
        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1):
                self.assertFalse(grid.is_land(*gpx_land_check._centre(row + dr, column + dc)))
        self.assertGreater(gpx_land_check._distance_m(LAND, (latitude, longitude)), 0)


class Module(unittest.TestCase):
    def test_the_grid_helper_uses_the_shipped_asset(self) -> None:
        self.assertEqual(gpx_land_check.land_mask.MASK_PATH.name, "land_mask_1km.bin.z")
        self.assertTrue(gpx_land_check.land_mask.available())

    def test_local_and_namespace_helpers(self) -> None:
        self.assertEqual(gpx_land_check._local("{http://www.topografix.com/GPX/1/1}rtept"), "rtept")
        self.assertEqual(gpx_land_check._local("rtept"), "rtept")
        root: Any = ET.fromstring('<gpx xmlns="http://www.topografix.com/GPX/1/1"/>')
        self.assertEqual(gpx_land_check._namespace(root), "http://www.topografix.com/GPX/1/1")
        self.assertEqual(gpx_land_check._namespace(ET.fromstring("<gpx/>")), "")


if __name__ == "__main__":
    unittest.main()
