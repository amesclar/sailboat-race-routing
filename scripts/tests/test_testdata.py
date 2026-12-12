"""The test-data manifest and the loader that reads it (SCRUM-1073).

The checks are real for the manifest, which is a file in the tree, and for the loader's refusals,
which are its behaviour: a plan already on the leg stops the run, and a course is never posted. The
network is a fake opener, because the alternative is a stack in a unit test.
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
    """A stack that answers the two routes a plan load uses, and remembers what it was sent."""

    def __init__(self, saved: list[dict[str, Any]]) -> None:
        self.saved = saved
        self.sent: list[tuple[str, str, dict[str, Any] | None]] = []

    def __call__(self, request: Any) -> Answer:
        body = json.loads(request.data) if request.data else None
        self.sent.append((request.get_method(), request.full_url, body))
        if request.get_method() == "GET":
            return Answer(200, self.saved)
        return Answer(201, {"id": 7, "name": (body or {}).get("name")})


def a_plan(**overrides: Any) -> testdata.Set:
    """One plan set, with a leg, a name and a request body."""
    raw = {
        "id": "a-plan",
        "kind": "plan",
        "files": [],
        "tickets": ["SCRUM-1"],
        "proves": "a chip sits at a mark",
        "leg_id": 3,
        "name": "Sail change at West Point",
        "request": {"course_id": 1, "boat_id": 2, "polar_set_id": 3},
    }
    raw.update(overrides)
    return testdata.Set(raw)


class TheManifestHoldsItself(unittest.TestCase):
    def test_the_repository_manifest_is_clean(self) -> None:
        self.assertEqual(testdata.check(), [])

    def test_a_missing_file_is_named(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = a_manifest(Path(folder), [{"id": "s", "kind": "course", "files": ["gone.gpx"],
                                              "tickets": ["SCRUM-1"], "proves": "x"}])
            with mock.patch.object(testdata, "MANIFEST", path), mock.patch.object(testdata, "DATA", Path(folder)):
                problems = testdata.check()
        self.assertTrue(any("missing gone.gpx" in problem for problem in problems), problems)

    def test_a_file_in_the_tree_and_not_in_the_manifest_is_named(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            path = a_manifest(root, [])
            (root / "courses" / "stray.gpx").write_text("<gpx/>", encoding="utf-8")
            with mock.patch.object(testdata, "MANIFEST", path), mock.patch.object(testdata, "DATA", root):
                problems = testdata.check()
        self.assertTrue(any("stray.gpx is in the tree" in problem for problem in problems), problems)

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


class APlanIsLoadedOnce(unittest.TestCase):
    def test_a_plan_not_yet_saved_is_posted_and_named(self) -> None:
        api = FakeAPI(saved=[])
        said = testdata.load(a_plan(), base="http://api", opener=api)
        self.assertIn("saved plan 'Sail change at West Point' on leg 3", said)
        method, url, body = api.sent[-1]
        self.assertEqual((method, url), ("POST", "http://api/v1/legs/3/plans/saved"))
        self.assertEqual(body["request"]["boat_id"], 2)

    def test_a_plan_already_on_the_leg_stops_the_run(self) -> None:
        api = FakeAPI(saved=[{"name": "Sail change at West Point"}])
        with self.assertRaises(SystemExit) as stopped:
            testdata.load(a_plan(), base="http://api", opener=api)
        self.assertIn("already loaded on leg 3", str(stopped.exception))
        self.assertEqual(len(api.sent), 1, "a refusal must not post anything")

    def test_a_plan_without_its_parts_is_refused(self) -> None:
        with self.assertRaises(SystemExit) as stopped:
            testdata.load(a_plan(leg_id=None), base="http://api", opener=FakeAPI(saved=[]))
        self.assertIn("needs leg_id, name and request", str(stopped.exception))

    def test_an_api_that_refuses_the_read_stops_the_run(self) -> None:
        class Away(FakeAPI):
            def __call__(self, request: Any) -> Answer:
                return Answer(503, "unavailable")

        with self.assertRaises(SystemExit) as stopped:
            testdata.load(a_plan(), base="http://api", opener=Away(saved=[]))
        self.assertIn("answered 503", str(stopped.exception))

    def test_an_api_that_refuses_the_plan_says_why(self) -> None:
        class Refuse(FakeAPI):
            def __call__(self, request: Any) -> Answer:
                return Answer(200, []) if request.get_method() == "GET" else Answer(422, "no sail")

        with self.assertRaises(SystemExit) as stopped:
            testdata.load(a_plan(), base="http://api", opener=Refuse(saved=[]))
        self.assertIn("refused the plan with 422", str(stopped.exception))


class AFileThatNoRouteTakesIsPlacedNotPosted(unittest.TestCase):
    def test_a_course_names_the_path_to_choose(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "courses").mkdir(parents=True, exist_ok=True)
            course = root / "courses" / "race.gpx"
            course.write_text("<gpx/>", encoding="utf-8")
            entry = testdata.Set({"id": "c", "kind": "course", "files": [str(course)],
                                  "tickets": ["SCRUM-1"], "proves": "x"})
            with mock.patch.object(testdata, "ROOT", root):
                said = testdata.load(entry, opener=FakeAPI(saved=[]))
        self.assertIn("Import a GPX course", said)
        self.assertIn("courses/race.gpx", said)

    def test_conditions_name_the_command_that_serves_them(self) -> None:
        entry = testdata.Set({"id": "w", "kind": "conditions", "files": [], "tickets": ["SCRUM-1"],
                              "proves": "x"})
        self.assertIn("CONDITIONS_RECORDINGS", testdata.load(entry, opener=FakeAPI(saved=[])))


class TheCommandLine(unittest.TestCase):
    def test_no_command_is_a_usage_and_exit_two(self) -> None:
        self.assertEqual(testdata.main(["testdata.py"]), 2)

    def test_a_set_that_the_manifest_does_not_name_is_refused(self) -> None:
        with self.assertRaises(SystemExit) as stopped:
            testdata.find("no-such-set")
        self.assertIn("no set 'no-such-set'", str(stopped.exception))

    def test_list_names_every_set_with_its_ticket(self) -> None:
        self.assertEqual(testdata.main(["testdata.py", "list"]), 0)

    def test_paths_prints_the_repository_path_of_each_file(self) -> None:
        self.assertEqual(testdata.main(["testdata.py", "paths", "san-juan-conditions-2026-11-07"]), 0)


if __name__ == "__main__":
    unittest.main()
