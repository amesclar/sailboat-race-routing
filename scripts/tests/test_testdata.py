"""The test-data manifest and the loader that reads it (SCRUM-1073, SCRUM-1075).

The checks are real for the manifest, which is a file in the tree, and for the loader's decisions,
which are its behaviour: a plan already saved stops the run before anything is made, and a store with
no boat of the hull stops it with a reason. The network is a fake opener that answers the routes a
load uses, because the alternative is a stack in a unit test.
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import testdata  # noqa: E402 - the script is imported once its own directory is on the path

ROOT = Path(__file__).resolve().parents[2]
EVENT = "Test data — San Juan, 7 November 2026"


def a_manifest(directory: Path, sets: list[dict[str, Any]]) -> Path:
    """Write a manifest into a temporary folder and point the script at it."""
    path = directory / "manifest.json"
    path.write_text(json.dumps({"sets": sets}), encoding="utf-8")
    (directory / "courses").mkdir(parents=True, exist_ok=True)
    return path


class Answer:
    """What an opener returns: a status and a body, in the shape `urlopen` gives."""

    def __init__(self, status: int, body: Any) -> None:
        self.status = status
        self._body = json.dumps(body).encode() if body is not None else b""

    def read(self) -> bytes:
        return self._body

    def __enter__(self) -> Answer:
        return self

    def __exit__(self, *_: object) -> None:
        return None


class FakeAPI:
    """A store that answers the five routes a plan load reads, and remembers what it was sent."""

    def __init__(self, *, boats: list[dict[str, Any]] | None = None, polars: list[dict[str, Any]] | None = None,
                 courses: list[dict[str, Any]] | None = None, saved: list[dict[str, Any]] | None = None,
                 events: list[dict[str, Any]] | None = None) -> None:
        self.events = events if events is not None else [
            {"id": 1, "name": EVENT, "legs": [{"id": 1, "number": 1, "name": "San Juan Islands"}]}
        ]
        self.boats = boats if boats is not None else [{"id": 5, "name": "Generic", "type": "J/120"}]
        self.polars = polars if polars is not None else [{"id": 9, "name": "J/120 class table"}]
        self.courses = courses if courses is not None else []
        self.saved = saved if saved is not None else []
        self.other_leg: list[dict[str, Any]] = []
        self.sent: list[tuple[str, str, dict[str, Any] | None]] = []

    def __call__(self, request: Any) -> Answer:
        import re

        body = json.loads(request.data) if request.data else None
        method, url = request.get_method(), request.full_url
        self.sent.append((method, url, body))
        route = url.split("http://api", 1)[-1]
        if method == "GET":
            if route == "/v1/events":
                return Answer(200, self.events)
            if route == "/v1/boats":
                return Answer(200, self.boats)
            if re.fullmatch(r"/v1/boats/\d+/polar-sets", route):
                return Answer(200, self.polars)
            if re.fullmatch(r"/v1/legs/\d+/courses", route):
                return Answer(200, self.courses)
            if re.fullmatch(r"/v1/legs/\d+/plans/saved", route):
                leg = int(route.split("/")[3])
                return Answer(200, self.saved if leg == 1 else self.other_leg)
            return Answer(404, "no route")
        if route == "/v1/events":
            return Answer(201, {"id": 1, "name": EVENT, "legs": [{"id": 1}]})
        if route == "/v1/legs/1/courses":
            return Answer(201, dict(body or {}, id=3))
        if route == "/v1/legs/1/plans/saved":
            return Answer(201, {"id": 11, "name": (body or {}).get("name"), "plan": {"legs": [{}, {}, {}, {}, {}, {}]}})
        return Answer(404, "no route")

    def posted(self, path: str) -> list[dict[str, Any] | None]:
        """The bodies sent to one path, so a refusal can prove it sent nothing."""
        return [body for method, url, body in self.sent if method == "POST" and url.endswith(path)]


def a_plan_file(root: Path) -> Path:
    """A plan set file in a temporary folder, shaped like the one the repository carries."""
    (root / "plans").mkdir(parents=True, exist_ok=True)
    path = root / "plans" / "p.json"
    path.write_text(json.dumps({
        "name": "a-plan — a sail change at a mark",
        "event": {"name": EVENT, "starts_on": "2026-11-07", "time_zone": "America/Los_Angeles",
                  "legs": [{"number": 1, "name": "San Juan Islands", "starts_at": "2026-11-07T16:00:00Z"}]},
        "boat": {"type": "J/120"},
        "course": {"kind": "verified", "source_quote": "courses/p.gpx", "marks": [{"name": "Start - Lydia Shoal", "latitude": 48.6,
                                                  "longitude": -122.77, "rounding": "none", "position": 0},
                                                 {"name": "James Island", "latitude": 48.51,
                                                  "longitude": -122.77, "rounding": "starboard", "position": 1}]},
        "request": {"starts_at": "2026-11-07T16:00:00Z", "step_seconds": 5, "change_margin": 0.02,
                    "conditions": {"wind_from_deg": 205, "wind_knots": 12, "current_set_deg": 14,
                                   "current_drift_knots": 0.58}},
    }), encoding="utf-8")
    return path


def a_plan_set(path: Path) -> testdata.Set:
    """One plan set pointing at that file."""
    return testdata.Set({"id": "a-plan", "kind": "plan", "label": "a-plan — a sail change at a mark",
                         "file": str(path), "files": [str(path)],
                         "tickets": ["SCRUM-1075"], "proves": "a chip sits at a mark"})


class TheManifestHoldsItself(unittest.TestCase):
    def test_the_repository_manifest_is_clean(self) -> None:
        self.assertEqual(testdata.check(), [])

    def test_a_missing_file_is_named_by_its_full_path(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            path = a_manifest(root, [{"id": "gone", "kind": "course", "files": ["gone.gpx"],
                                      "label": "Imported from gone.gpx", "tickets": ["SCRUM-1"], "proves": "x"}])
            with mock.patch.object(testdata, "ROOT", root), mock.patch.object(testdata, "MANIFEST", path), \
                    mock.patch.object(testdata, "DATA", root):
                problems = testdata.check()
        self.assertEqual(problems, [f"gone: missing {(root / 'gone.gpx').resolve()}"])

    def test_a_file_in_the_tree_and_not_in_the_manifest_is_named_by_its_full_path(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            path = a_manifest(root, [])
            stray = root / "courses" / "stray.gpx"
            stray.write_text("<gpx/>", encoding="utf-8")
            with mock.patch.object(testdata, "ROOT", root), mock.patch.object(testdata, "MANIFEST", path), \
                    mock.patch.object(testdata, "DATA", root):
                problems = testdata.check()
        self.assertTrue(any(f"{stray.resolve()} is in the tree" in problem for problem in problems), problems)

    def test_a_duplicate_id_an_unknown_kind_and_no_ticket_are_each_named(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            path = a_manifest(root, [
                {"id": "same", "kind": "course", "files": [], "tickets": [], "proves": ""},
                {"id": "same", "kind": "sailing", "files": [], "tickets": ["SCRUM-2"], "proves": "x"},
            ])
            with mock.patch.object(testdata, "MANIFEST", path), mock.patch.object(testdata, "DATA", root):
                problems = testdata.check()
        joined = "\n".join(problems)
        self.assertIn("two sets share this id", joined)
        self.assertIn("unknown kind 'sailing'", joined)
        self.assertIn("names no ticket", joined)

    def test_a_missing_depth_chart_is_named(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            path = a_manifest(root, [{"id": "s", "kind": "conditions", "files": [], "tickets": ["SCRUM-1"],
                                      "proves": "x", "depth_chart": "no/chart.geojson.gz"}])
            with mock.patch.object(testdata, "MANIFEST", path), mock.patch.object(testdata, "DATA", root):
                problems = testdata.check()
        self.assertTrue(any("missing depth chart" in problem for problem in problems), problems)

    def test_a_set_with_no_label_is_named(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            path = a_manifest(root, [{"id": "s", "kind": "course", "files": [], "tickets": ["SCRUM-1"],
                                      "proves": "x"}])
            with mock.patch.object(testdata, "MANIFEST", path), mock.patch.object(testdata, "DATA", root):
                problems = testdata.check()
        self.assertTrue(any("has no label" in problem for problem in problems), problems)

    def test_a_course_id_that_is_not_its_file_stem_is_named(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "courses").mkdir()
            (root / "courses" / "race.gpx").write_text("<gpx/>", encoding="utf-8")
            path = a_manifest(root, [{"id": "other", "kind": "course", "files": ["courses/race.gpx"],
                                      "label": "Imported from race.gpx", "tickets": ["SCRUM-1"], "proves": "x"}])
            with mock.patch.object(testdata, "ROOT", root), mock.patch.object(testdata, "MANIFEST", path), \
                    mock.patch.object(testdata, "DATA", root):
                problems = testdata.check()
        self.assertTrue(any("a course set id is its GPX file stem 'race'" in p for p in problems), problems)

    def test_a_course_label_that_is_not_its_file_name_is_named(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "courses").mkdir()
            (root / "courses" / "race.gpx").write_text("<gpx/>", encoding="utf-8")
            path = a_manifest(root, [{"id": "race", "kind": "course", "files": ["courses/race.gpx"],
                                      "label": "Imported from other.gpx", "tickets": ["SCRUM-1"], "proves": "x"}])
            with mock.patch.object(testdata, "ROOT", root), mock.patch.object(testdata, "MANIFEST", path), \
                    mock.patch.object(testdata, "DATA", root):
                problems = testdata.check()
        self.assertTrue(any("is not 'Imported from race.gpx'" in p for p in problems), problems)

    def test_a_plan_name_that_does_not_start_with_its_set_id_is_named(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "p.json").write_text(json.dumps({"name": "Something else"}), encoding="utf-8")
            path = a_manifest(root, [{"id": "a-plan", "kind": "plan", "file": str(root / "p.json"),
                                      "files": [str(root / "p.json")], "label": "Something else",
                                      "tickets": ["SCRUM-1"], "proves": "x"}])
            with mock.patch.object(testdata, "MANIFEST", path), mock.patch.object(testdata, "DATA", root):
                problems = testdata.check()
        self.assertTrue(any("does not start with the set id" in problem for problem in problems), problems)

    def test_a_plan_label_that_is_not_its_files_name_is_named(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "p.json").write_text(json.dumps({"name": "a-plan — one thing"}), encoding="utf-8")
            path = a_manifest(root, [{"id": "a-plan", "kind": "plan", "file": str(root / "p.json"),
                                      "files": [str(root / "p.json")], "label": "a-plan — another thing",
                                      "tickets": ["SCRUM-1"], "proves": "x"}])
            with mock.patch.object(testdata, "MANIFEST", path), mock.patch.object(testdata, "DATA", root):
                problems = testdata.check()
        self.assertTrue(any("is not the plan's name" in problem for problem in problems), problems)

    def test_a_plan_with_no_file_is_named(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            path = a_manifest(root, [{"id": "p", "kind": "plan", "files": ["p.json"],
                                      "tickets": ["SCRUM-1"], "proves": "x"}])
            (root / "p.json").write_text("{}", encoding="utf-8")
            with mock.patch.object(testdata, "MANIFEST", path), mock.patch.object(testdata, "DATA", root):
                problems = testdata.check()
        self.assertTrue(any("names the file it loads through 'file'" in problem for problem in problems), problems)


class APlanIsMadeFromItsFile(unittest.TestCase):
    def test_the_event_the_course_and_the_plan_are_made_in_that_order(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            entry = a_plan_set(a_plan_file(root))
            api = FakeAPI()
            with mock.patch.object(testdata, "ROOT", root):
                said = testdata.load(entry, base="http://api", opener=api)
        self.assertIn("saved plan 'a-plan — a sail change at a mark' on leg 1", said)
        self.assertIn("6 legs", said)
        self.assertEqual(len(api.posted("/v1/legs/1/courses")), 1)
        request = api.posted("/v1/legs/1/plans/saved")[0]["request"]
        self.assertEqual((request["course_id"], request["boat_id"], request["polar_set_id"]), (3, 5, 9))

    def test_a_course_the_leg_already_has_is_reused(self) -> None:
        marks = [{"name": "Start - Lydia Shoal"}, {"name": "James Island"}]
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            entry = a_plan_set(a_plan_file(root))
            api = FakeAPI(courses=[{"id": 7, "marks": marks}])
            with mock.patch.object(testdata, "ROOT", root):
                testdata.load(entry, base="http://api", opener=api)
        self.assertEqual(api.posted("/v1/legs/1/courses"), [])
        self.assertEqual(api.posted("/v1/legs/1/plans/saved")[0]["request"]["course_id"], 7)

    def test_a_store_with_another_event_saves_on_the_leg_the_page_opens(self) -> None:
        other = {"id": 9, "name": "Round the County 2026", "legs": [{"id": 1, "number": 1}]}
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            entry = a_plan_set(a_plan_file(root))
            api = FakeAPI(events=[other])
            with mock.patch.object(testdata, "ROOT", root):
                said = testdata.load(entry, base="http://api", opener=api)
        self.assertIn("on leg 1 of 'Round the County 2026'", said)
        self.assertEqual(api.posted("/v1/events"), [])
        self.assertEqual(len(api.posted("/v1/legs/1/plans/saved")), 1)

    def test_a_plan_on_another_leg_does_not_stop_the_run(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            entry = a_plan_set(a_plan_file(root))
            api = FakeAPI()
            api.other_leg = [{"id": 4, "name": "a-plan — a sail change at a mark"}]
            with mock.patch.object(testdata, "ROOT", root):
                said = testdata.load(entry, base="http://api", opener=api)
        self.assertIn("on leg 1 of", said)
        self.assertEqual(len(api.posted("/v1/legs/1/plans/saved")), 1)

    def test_an_empty_store_gets_the_sets_own_event(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            entry = a_plan_set(a_plan_file(root))
            api = FakeAPI(events=[])
            with mock.patch.object(testdata, "ROOT", root):
                said = testdata.load(entry, base="http://api", opener=api)
        self.assertEqual(len(api.posted("/v1/events")), 1)
        self.assertIn("on leg 1 of 'Test data", said)

    def test_the_event_is_reused_when_the_store_holds_it(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            entry = a_plan_set(a_plan_file(root))
            api = FakeAPI()
            with mock.patch.object(testdata, "ROOT", root):
                testdata.load(entry, base="http://api", opener=api)
        self.assertEqual(api.posted("/v1/events"), [])

    def test_a_plan_already_saved_stops_the_run_before_anything_is_made(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            entry = a_plan_set(a_plan_file(root))
            api = FakeAPI(saved=[{"id": 4, "name": "a-plan — a sail change at a mark"}])
            with mock.patch.object(testdata, "ROOT", root), self.assertRaises(SystemExit) as stopped:
                testdata.load(entry, base="http://api", opener=api)
        self.assertIn("already loaded on leg 1 as 'a-plan", str(stopped.exception))
        self.assertEqual(api.posted("/v1/events"), [])
        self.assertEqual(api.posted("/v1/legs/1/courses"), [])
        self.assertEqual(api.posted("/v1/legs/1/plans/saved"), [])

    def test_the_course_is_posted_with_the_page_s_provenance(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            entry = a_plan_set(a_plan_file(root))
            api = FakeAPI()
            with mock.patch.object(testdata, "ROOT", root):
                testdata.load(entry, base="http://api", opener=api)
        self.assertEqual(api.posted("/v1/legs/1/courses")[0]["source_quote"], "Imported from p.gpx")

    def test_a_store_with_no_boat_of_the_hull_stops_the_run(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            entry = a_plan_set(a_plan_file(root))
            api = FakeAPI(boats=[{"id": 5, "name": "Generic", "type": "Olson 25"}])
            with mock.patch.object(testdata, "ROOT", root), self.assertRaises(SystemExit) as stopped:
                testdata.load(entry, base="http://api", opener=api)
        self.assertIn("no boat of type J/120", str(stopped.exception))
        self.assertEqual(api.posted("/v1/legs/1/plans/saved"), [])

    def test_a_boat_with_no_polar_table_stops_the_run(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            entry = a_plan_set(a_plan_file(root))
            api = FakeAPI(polars=[])
            with mock.patch.object(testdata, "ROOT", root), self.assertRaises(SystemExit) as stopped:
                testdata.load(entry, base="http://api", opener=api)
        self.assertIn("reads no polar table", str(stopped.exception))

    def test_a_set_file_that_went_stops_the_run(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            entry = a_plan_set(root / "plans" / "gone.json")
            with mock.patch.object(testdata, "ROOT", root), self.assertRaises(SystemExit) as stopped:
                testdata.load(entry, base="http://api", opener=FakeAPI())
        self.assertIn(f"missing {(root / 'plans' / 'gone.json').resolve()}", str(stopped.exception))

    def test_an_api_that_is_not_running_says_how_to_start_it(self) -> None:
        import urllib.error

        def away(request: Any) -> Answer:
            raise urllib.error.URLError("Connection refused")

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            entry = a_plan_set(a_plan_file(root))
            with mock.patch.object(testdata, "ROOT", root), self.assertRaises(SystemExit) as stopped:
                testdata.load(entry, base="http://api", opener=away)
        self.assertIn("Start the stack with ./dev up", str(stopped.exception))

    def test_an_api_that_refuses_a_route_says_what_it_said(self) -> None:
        import io
        import urllib.error

        class Refuse(FakeAPI):
            def __call__(self, request: Any) -> Answer:
                if request.full_url.endswith("/v1/boats"):
                    return Answer(200, self.boats)
                raise urllib.error.HTTPError(request.full_url, 500, "boom", {}, io.BytesIO(b"boom"))

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            entry = a_plan_set(a_plan_file(root))
            with mock.patch.object(testdata, "ROOT", root), self.assertRaises(SystemExit) as stopped:
                testdata.load(entry, base="http://api", opener=Refuse())
        self.assertIn("the API answered 500", str(stopped.exception))


class AFileThatNoRouteTakesIsPlacedNotPosted(unittest.TestCase):
    def test_a_course_names_the_absolute_path_to_choose(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            (root / "courses").mkdir(parents=True, exist_ok=True)
            course = root / "courses" / "race.gpx"
            course.write_text("<gpx/>", encoding="utf-8")
            entry = testdata.Set({"id": "c", "kind": "course", "files": [str(course)],
                                  "tickets": ["SCRUM-1"], "proves": "x"})
            with mock.patch.object(testdata, "ROOT", root):
                said = testdata.load(entry, opener=FakeAPI())
        self.assertIn("Import a GPX course", said)
        self.assertIn(f"and choose {course.resolve()}", said)
        self.assertNotIn("choose courses/race.gpx", said)

    def test_a_course_names_the_row_the_page_shows(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "courses").mkdir(parents=True, exist_ok=True)
            course = root / "courses" / "race.gpx"
            course.write_text("<gpx/>", encoding="utf-8")
            entry = testdata.Set({"id": "c", "kind": "course", "label": "Imported from race.gpx",
                                  "files": [str(course)], "tickets": ["SCRUM-1"], "proves": "x"})
            with mock.patch.object(testdata, "ROOT", root):
                said = testdata.load(entry, opener=FakeAPI())
        self.assertIn("the row then reads 'Imported from race.gpx'", said)

    def test_conditions_name_the_command_that_serves_them(self) -> None:
        entry = testdata.Set({"id": "w", "kind": "conditions", "files": [], "tickets": ["SCRUM-1"],
                              "proves": "x"})
        self.assertIn("CONDITIONS_RECORDINGS", testdata.load(entry, opener=FakeAPI()))

    def test_a_polar_set_names_the_control_that_imports_it(self) -> None:
        entry = testdata.Set({"id": "polar-sample", "kind": "boat", "files": [],
                              "tickets": ["SCRUM-1"], "proves": "x",
                              "load": "in the boat's polar view, choose Import and pick polar-sample.csv"})
        self.assertIn("choose Import and pick polar-sample.csv", testdata.load(entry, opener=FakeAPI()))

    def test_a_polar_set_names_the_full_path_to_choose(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            (root / "polar").mkdir(parents=True, exist_ok=True)
            polar = root / "polar" / "sample.csv"
            polar.write_text("TWA/TWS,4\n60,4.49\n", encoding="utf-8")
            with mock.patch.object(testdata, "ROOT", root):
                entry = testdata.Set({"id": "p", "kind": "boat", "label": "sample.csv",
                                      "files": ["polar/sample.csv"], "tickets": ["SCRUM-1"],
                                      "proves": "x",
                                      "load": "in the boat's polar view, choose Import and pick polar/sample.csv"})
                said = testdata.load(entry, opener=FakeAPI())
        self.assertIn(f"pick {polar.resolve()}", said)
        self.assertNotIn("pick polar/sample.csv", said)


class TheCommandLine(unittest.TestCase):
    def test_no_command_is_a_usage_and_exit_two(self) -> None:
        self.assertEqual(testdata.main(["testdata.py"]), 2)

    def test_a_set_that_the_manifest_does_not_name_is_refused(self) -> None:
        with self.assertRaises(SystemExit) as stopped:
            testdata.find("no-such-set")
        self.assertIn("no set 'no-such-set'", str(stopped.exception))

    def test_list_names_every_set_with_its_ticket(self) -> None:
        self.assertEqual(testdata.main(["testdata.py", "list"]), 0)

    def test_list_prints_the_label_under_each_set(self) -> None:
        import contextlib
        import io

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            path = a_manifest(root, [{"id": "s", "kind": "course", "label": "Imported from s.gpx",
                                      "files": [], "tickets": ["SCRUM-1"], "proves": "x"}])
            said = io.StringIO()
            with mock.patch.object(testdata, "MANIFEST", path), mock.patch.object(testdata, "DATA", root), \
                    contextlib.redirect_stdout(said):
                testdata.main(["testdata.py", "list"])
        self.assertIn("look for: Imported from s.gpx", said.getvalue())

    def test_paths_prints_the_absolute_path_of_each_file(self) -> None:
        import contextlib
        import io

        entry = testdata.find("san-juan-offshore")
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            self.assertEqual(testdata.main(["testdata.py", "paths", "san-juan-offshore"]), 0)
        lines = said.getvalue().splitlines()
        self.assertEqual(lines, [str(path.resolve()) for path in entry.files])
        self.assertTrue(all(Path(line).is_absolute() for line in lines))

    def test_paths_prints_the_same_absolute_path_from_another_folder(self) -> None:
        import contextlib
        import io
        import os

        entry = testdata.find("san-juan-offshore")
        said = io.StringIO()
        with tempfile.TemporaryDirectory() as folder:
            previous = Path.cwd()
            os.chdir(folder)
            try:
                with contextlib.redirect_stdout(said):
                    self.assertEqual(testdata.main(["testdata.py", "paths", "san-juan-offshore"]), 0)
            finally:
                os.chdir(previous)
        self.assertEqual(said.getvalue().splitlines(), [str(path.resolve()) for path in entry.files])


if __name__ == "__main__":
    unittest.main()
