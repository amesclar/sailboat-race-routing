"""The regression report (SCRUM-1064).

No test runs the browser suite or reaches Jira: the report is built from a run's JSON, and that
parsing is what these tests hold. The registry itself is read too, so a spec added without its
ticket fails here rather than in a round.
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import regression  # noqa: E402 - the script is imported once its own directory is on the path

REPORT = {
    "suites": [
        {
            "file": "smoke.spec.ts",
            "specs": [
                {
                    "file": "smoke.spec.ts",
                    "tests": [{"results": [{"status": "passed"}]}],
                }
            ],
        },
        {
            "file": "seed.spec.ts",
            "suites": [
                {
                    "file": "seed.spec.ts",
                    "specs": [
                        {"file": "seed.spec.ts", "tests": [{"results": [{"status": "failed"}]}]}
                    ],
                }
            ],
        },
    ]
}


def registry(*entries: tuple[str, str]) -> Path:
    handle = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8")
    json.dump({"tickets": [{"ticket": key, "cover": cover} for key, cover in entries]}, handle)
    handle.close()
    return Path(handle.name)


class RegistryTest(unittest.TestCase):
    def test_the_committed_registry_names_every_spec(self) -> None:
        entries = regression.load_registry()

        self.assertEqual(regression.unregistered(entries, regression.spec_files()), [])

    def test_a_spec_with_no_ticket_is_named(self) -> None:
        entries = regression.load_registry(registry(("SCRUM-1", "smoke.spec.ts")))

        self.assertEqual(
            regression.unregistered(entries, ["smoke.spec.ts", "new.spec.ts"]),
            ["new.spec.ts has no ticket"],
        )

    def test_a_cover_with_no_spec_is_named(self) -> None:
        entries = regression.load_registry(registry(("SCRUM-1", "gone.spec.ts")))

        self.assertEqual(
            regression.unregistered(entries, ["smoke.spec.ts"]),
            ["smoke.spec.ts has no ticket", "gone.spec.ts is not a spec"],
        )

    def test_a_key_that_is_not_a_ticket_is_refused(self) -> None:
        with self.assertRaises(regression.Refused):
            regression.load_registry(registry(("SCRUM-1", "smoke.spec.ts"), ("S-1", "seed.spec.ts")))

    def test_a_ticket_twice_is_refused(self) -> None:
        with self.assertRaises(regression.Refused):
            regression.load_registry(
                registry(("SCRUM-1", "smoke.spec.ts"), ("SCRUM-1", "seed.spec.ts"))
            )


class ReportTest(unittest.TestCase):
    def test_the_worst_answer_a_spec_gave_is_the_one_reported(self) -> None:
        results = regression.parse_results(json.dumps(REPORT))

        self.assertEqual(results, {"smoke.spec.ts": "pass", "seed.spec.ts": "fail"})

    def test_eyes_only_is_questionable_and_a_missing_spec_is_a_fail(self) -> None:
        entries = [
            {"ticket": "SCRUM-1", "cover": "eyes only"},
            {"ticket": "SCRUM-2", "cover": "seed.spec.ts"},
        ]

        pairs = regression.verdicts(entries, {"smoke.spec.ts": "pass"})

        self.assertEqual(pairs, [("SCRUM-1", "questionable"), ("SCRUM-2", "fail")])

    def test_a_skipped_spec_is_questionable_not_a_pass(self) -> None:
        report = {"suites": [{"specs": [{"file": "a.spec.ts", "tests": [{"results": [{"status": "skipped"}]}]}]}]}

        self.assertEqual(regression.parse_results(json.dumps(report)), {"a.spec.ts": "questionable"})

    def test_the_comment_is_one_line_per_ticket_in_registry_order(self) -> None:
        lines = regression.report_lines([("SCRUM-2", "pass"), ("SCRUM-1", "fail")])

        self.assertEqual(lines, ["SCRUM-2 - pass", "SCRUM-1 - fail"])

    def test_a_run_that_prints_no_report_is_refused(self) -> None:
        with self.assertRaises(regression.Refused):
            regression.parse_results("")


if __name__ == "__main__":
    unittest.main()
