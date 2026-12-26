"""The payload check (SCRUM-1385): a saved response passes or fails the step's fixed values."""

from __future__ import annotations

import contextlib
import io
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import payload_check  # noqa: E402

PAGE = ROOT / "docs" / "manual-checks.md"
CONDITIONS = {
    "wind": {
        "source": "NOAA HRRR (3 km) via Open-Meteo",
        "mode": "archived",
        "resolution_km": 3,
        "retrieved_at": "2026-12-26T14:00:00Z",
    }
}
PLAN = {
    "legs": [
        {
            "index": 1,
            "distance_nm": 2.0,
            "tws_knots": 12.0,
            "wind_from_deg": 200.0,
            "end_tws_knots": 14.0,
            "end_wind_from_deg": 210.0,
            "started_at": "2026-11-07T18:00:00Z",
            "arrived_at": "2026-11-07T21:00:00Z",
            "sail_changes": [
                {
                    "sail": "Genoa 1",
                    "distance_nm": 0.8,
                    "from_seconds": 900.0,
                    "latitude": 48.4,
                    "longitude": -122.8,
                }
            ],
        }
    ]
}


class Run(unittest.TestCase):
    def call(self, *argv: str) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            status = payload_check.main(list(argv))
        return status, out.getvalue(), err.getvalue()

    def files(self, *docs: Any) -> list[str]:
        made: list[str] = []
        for doc in docs:
            handle = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False)
            json.dump(doc, handle)
            handle.close()
            made.append(handle.name)
        self.addCleanup(lambda: [Path(path).unlink(missing_ok=True) for path in made])
        return made


class Conditions(Run):
    def test_a_recorded_conditions_response_passes(self) -> None:
        status, out, _ = self.call("SCRUM-1106.1", *self.files(CONDITIONS))
        self.assertEqual(status, 0)
        self.assertEqual(out.count("PASS  "), 4)
        self.assertNotIn("FAIL  ", out)

    def test_a_wrong_mode_fails_and_names_what_it_found(self) -> None:
        bad = {"wind": {**CONDITIONS["wind"], "mode": "forecast"}}
        status, out, _ = self.call("SCRUM-1106.1", *self.files(bad))
        self.assertEqual(status, 1)
        self.assertIn("FAIL  wind.mode: expected `archived`, found `forecast`", out)

    def test_a_missing_field_fails(self) -> None:
        status, out, _ = self.call("SCRUM-1106.1", *self.files({"wind": {}}))
        self.assertEqual(status, 1)
        self.assertIn("FAIL  wind.source", out)

    def test_a_malformed_file_is_a_bad_call(self) -> None:
        handle = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False)
        handle.write("not json")
        handle.close()
        self.addCleanup(lambda: Path(handle.name).unlink(missing_ok=True))
        status, _, err = self.call("SCRUM-1106.1", handle.name)
        self.assertEqual(status, 2)
        self.assertIn("not valid JSON", err)

    def test_a_missing_file_is_a_bad_call(self) -> None:
        status, _, err = self.call("SCRUM-1106.1", "/nonexistent/conditions.json")
        self.assertEqual(status, 2)
        self.assertIn("cannot read", err)

    def test_no_arguments_prints_usage(self) -> None:
        status, _, err = self.call()
        self.assertEqual(status, 2)
        self.assertIn("usage:", err)

    def test_an_unknown_case_names_the_cases(self) -> None:
        status, _, err = self.call("SCRUM-0.0", "x.json")
        self.assertEqual(status, 2)
        self.assertIn("SCRUM-1106.1", err)

    def test_a_case_with_the_wrong_number_of_files_is_refused(self) -> None:
        status, _, err = self.call("SCRUM-1211.2", "one.json")
        self.assertEqual(status, 2)
        self.assertIn("needs 3 file(s)", err)

    def test_a_file_that_is_not_a_plan_is_refused(self) -> None:
        status, _, err = self.call("SCRUM-1103.2", *self.files({"no": "legs"}))
        self.assertEqual(status, 2)
        self.assertIn("no `legs` list", err)

    def test_stdin_reads_the_paste(self) -> None:
        old = sys.stdin
        sys.stdin = io.StringIO(json.dumps(CONDITIONS))
        self.addCleanup(setattr, sys, "stdin", old)
        self.assertEqual(payload_check.read_file("-"), CONDITIONS)


class WindEnds(Run):
    def test_a_long_leg_that_differs_passes(self) -> None:
        status, out, _ = self.call("SCRUM-1103.2", *self.files(PLAN))
        self.assertEqual(status, 0)
        self.assertIn("differs at its twin ends (1 checked)", out)

    def test_a_long_leg_with_the_same_ends_fails(self) -> None:
        leg = {"end_tws_knots": 12.0, "end_wind_from_deg": 200.0}
        plan = {"legs": [{**PLAN["legs"][0], **leg}]}
        status, out, _ = self.call("SCRUM-1103.2", *self.files(plan))
        self.assertEqual(status, 1)
        self.assertIn("FAIL  every leg over two hours differs", out)

    def test_a_short_plan_has_no_twin_ends_to_compare(self) -> None:
        leg = {"arrived_at": "2026-11-07T19:00:00Z"}
        plan = {"legs": [{**PLAN["legs"][0], **leg}]}
        status, out, _ = self.call("SCRUM-1103.2", *self.files(plan))
        self.assertEqual(status, 0)
        self.assertIn("no leg is longer than two hours", out)

    def test_a_missing_end_field_fails(self) -> None:
        plan = {"legs": [{k: v for k, v in PLAN["legs"][0].items() if k != "end_tws_knots"}]}
        status, out, _ = self.call("SCRUM-1103.2", *self.files(plan))
        self.assertEqual(status, 1)
        self.assertIn("missing on leg 1: end_tws_knots", out)


class SailChanges(Run):
    def test_a_change_inside_its_leg_passes(self) -> None:
        status, out, _ = self.call("SCRUM-1104.2", *self.files(PLAN))
        self.assertEqual(status, 0)
        self.assertIn("every sail change sits inside its leg (1 checked)", out)

    def test_a_plan_with_no_change_fails(self) -> None:
        plan = {"legs": [{**PLAN["legs"][0], "sail_changes": []}]}
        status, out, _ = self.call("SCRUM-1104.2", *self.files(plan))
        self.assertEqual(status, 1)
        self.assertIn("FAIL  the plan carries at least one sail change", out)

    def test_a_change_past_the_leg_fails(self) -> None:
        change = {**PLAN["legs"][0]["sail_changes"][0], "distance_nm": 5.0}
        plan = {"legs": [{**PLAN["legs"][0], "sail_changes": [change]}]}
        status, out, _ = self.call("SCRUM-1104.2", *self.files(plan))
        self.assertEqual(status, 1)
        self.assertIn("FAIL  every sail change sits inside its leg", out)

    def test_a_change_without_a_sail_fails(self) -> None:
        change = {k: v for k, v in PLAN["legs"][0]["sail_changes"][0].items() if k != "sail"}
        plan = {"legs": [{**PLAN["legs"][0], "sail_changes": [change]}]}
        status, out, _ = self.call("SCRUM-1104.2", *self.files(plan))
        self.assertEqual(status, 1)
        self.assertIn("short on leg 1", out)

    def test_a_leg_without_the_list_fails(self) -> None:
        leg = {k: v for k, v in PLAN["legs"][0].items() if k != "sail_changes"}
        status, out, _ = self.call("SCRUM-1104.2", *self.files({"legs": [leg]}))
        self.assertEqual(status, 1)
        self.assertIn("missing on leg 1", out)


class Validation(Run):
    BODY = {
        "course_id": 4,
        "positions": [
            {"latitude": 48.4, "longitude": -122.8},
            {"latitude": 48.5, "longitude": -122.9},
        ],
    }

    def test_six_marks_pass_the_check_step(self) -> None:
        body = {
            "course_id": 4,
            "positions": [{"latitude": 48.4 + i / 100, "longitude": -122.8} for i in range(6)],
        }
        status, out, _ = self.call("SCRUM-659.1", *self.files(body))
        self.assertEqual(status, 0)
        self.assertIn("at least 6 marks (6 found)", out)

    def test_fewer_than_six_marks_fails_the_check_step(self) -> None:
        status, out, _ = self.call("SCRUM-659.1", *self.files(self.BODY))
        self.assertEqual(status, 1)
        self.assertIn("FAIL  positions holds at least 6 marks (2 found)", out)

    def test_six_marks_pass_the_landing_step(self) -> None:
        body = {
            "course_id": 4,
            "positions": [{"latitude": 48.4 + i / 100, "longitude": -122.8} for i in range(6)],
        }
        status, out, _ = self.call("SCRUM-1004.1", *self.files(body))
        self.assertEqual(status, 0)
        self.assertIn("at least 6 marks (6 found)", out)

    def test_fewer_than_six_marks_fails_the_landing_step(self) -> None:
        status, out, _ = self.call("SCRUM-1004.1", *self.files(self.BODY))
        self.assertEqual(status, 1)
        self.assertIn("FAIL  positions holds at least 6 marks (2 found)", out)

    def test_a_point_without_a_latitude_fails(self) -> None:
        body = {
            "course_id": 4,
            "positions": [{"latitude": 48.4, "longitude": -122.8}, {"longitude": -122.9}],
        }
        status, out, _ = self.call("SCRUM-659.1", *self.files(body))
        self.assertEqual(status, 1)
        self.assertIn("FAIL  every position carries a latitude", out)


class SavedPlan(Run):
    BODY = {
        "name": "Saturday",
        "request": {
            "starts_at": "2026-12-26T18:00:00Z",
            "course_id": 4,
            "boat_id": 1,
            "polar_set_id": 2,
        },
    }

    def test_a_named_save_passes_both_steps(self) -> None:
        for case in ("SCRUM-839.1", "SCRUM-999.1"):
            status, out, _ = self.call(case, *self.files(self.BODY))
            self.assertEqual(status, 0, case)
            self.assertIn("name is `Saturday`", out)

    def test_another_name_fails(self) -> None:
        status, out, _ = self.call("SCRUM-839.1", *self.files({**self.BODY, "name": "Friday"}))
        self.assertEqual(status, 1)
        self.assertIn("FAIL  name: expected `Saturday`, found `Friday`", out)

    def test_a_request_without_inputs_fails(self) -> None:
        body = {"name": "Saturday", "request": {}}
        status, out, _ = self.call("SCRUM-999.1", *self.files(body))
        self.assertEqual(status, 1)
        self.assertIn("FAIL  request holds the plan's inputs", out)


class PolarId(Run):
    def test_the_same_id_in_three_files_passes(self) -> None:
        docs = (
            {"id": 9, "name": "polar-sample"},
            [{"id": 9, "name": "polar-sample"}],
            {"polar_set_id": 9},
        )
        status, out, _ = self.call("SCRUM-1211.2", *self.files(*docs))
        self.assertEqual(status, 0)
        self.assertIn("id `9`", out)

    def test_a_plan_on_another_polar_fails(self) -> None:
        docs = (
            {"id": 9, "name": "polar-sample"},
            [{"id": 9, "name": "polar-sample"}],
            {"polar_set_id": 2},
        )
        status, out, _ = self.call("SCRUM-1211.2", *self.files(*docs))
        self.assertEqual(status, 1)
        self.assertIn("FAIL  the plan request's polar_set_id", out)

    def test_an_import_of_another_row_fails(self) -> None:
        docs = ({"id": 9, "name": "other"}, [], {"polar_set_id": 9})
        status, out, _ = self.call("SCRUM-1211.2", *self.files(*docs))
        self.assertEqual(status, 1)
        self.assertIn("FAIL  the import response is the `polar-sample` row", out)


class TheDocsNameCases(unittest.TestCase):
    """Every case a step names exists, and every case is named by a step."""

    def test_every_named_case_exists(self) -> None:
        named = set(re.findall(r"\./dev check (SCRUM-\d+\.\d+)", PAGE.read_text(encoding="utf-8")))
        self.assertTrue(named, "no step names a payload check case")
        self.assertEqual(sorted(named - set(payload_check.CASES)), [])

    def test_every_case_is_named_by_a_step(self) -> None:
        named = set(re.findall(r"\./dev check (SCRUM-\d+\.\d+)", PAGE.read_text(encoding="utf-8")))
        self.assertEqual(sorted(set(payload_check.CASES) - named), [])

    def test_dev_dispatches_the_check(self) -> None:
        dev = (ROOT / "dev").read_text(encoding="utf-8")
        self.assertIn('check) shift; exec python3 scripts/payload_check.py "$@" ;;', dev)
        self.assertIn("./dev check SCRUM-1106.1", dev)


if __name__ == "__main__":
    unittest.main()
