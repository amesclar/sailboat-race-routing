"""The manual-round freeze and its check (SCRUM-1058, SCRUM-1413)."""

from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import freeze  # noqa: E402 - the script is imported once its own directory is on the path

OPEN = {
    "round": "SCRUM-1247",
    "version": "0.2.5",
    "commit": "2aa8418",
    "branch": "testing/0.2.5",
    "opened": "2026-12-21",
    "round_closed": False,
}
CLOSED_ROUND = {**OPEN, "round_closed": True}
CLOSED = {"round": None, "branch": "testing/0.2.5"}


def a_record(folder: str, record: dict) -> Path:
    path = Path(folder) / "freeze.json"
    path.write_text(json.dumps(record), encoding="utf-8")
    return path


class ThePathRule(unittest.TestCase):
    def test_coding_paths_are_blocked(self) -> None:
        for path in (
            "apps/api/app/evaluate.py",
            "apps/web/src/Schedule.tsx",
            "apps/web/src/bearingGlyphs.tsx",
            "apps/web/src/vendor/widget.ts",
            "apps/web/package.json",
            "apps/web/vite.config.ts",
            "apps/api/pyproject.toml",
            "apps/api/uv.lock",
            "VERSION",
            "compose.yaml",
            "Dockerfile",
            "deploy/service.yaml",
        ):
            self.assertTrue(freeze.is_coding(path), path)

    def test_docs_tests_data_and_tooling_are_not_coding(self) -> None:
        for path in (
            "docs/manual-checks.md",
            "docs/freeze.json",
            "docs/release.md",
            "README.md",
            ".rules/local/release.md",
            "scripts/freeze.py",
            "scripts/tests/test_freeze.py",
            "fixtures/data/manifest.json",
            "apps/web/src/Schedule.test.tsx",
            "apps/web/src/PlanPrint.test.tsx",
            "apps/web/src/fixtures/gpx/small-clean-course.gpx",
            "apps/api/tests/test_evaluate.py",
            ".github/workflows/rules.yml",
            "tools.lock",
            "rules.json",
            "dev",
        ):
            self.assertFalse(freeze.is_coding(path), path)


class TheRecord(unittest.TestCase):
    def test_an_open_round_names_its_testing_branch_and_build(self) -> None:
        said = freeze.status(OPEN)
        self.assertIn("SCRUM-1247", said)
        self.assertIn("testing/0.2.5", said)
        self.assertIn("0.2.5-2aa8418", said)
        self.assertIn("develop is open for code", said)

    def test_a_closed_round_says_freeze_until_cut(self) -> None:
        said = freeze.status(CLOSED_ROUND)
        self.assertIn("round closed, freeze until cut", said)
        self.assertIn("testing/0.2.5", said)
        self.assertIn("0.2.5-2aa8418", said)

    def test_a_closed_or_missing_round_is_not_frozen(self) -> None:
        self.assertIn("not frozen", freeze.status(CLOSED))
        self.assertIn("not frozen", freeze.status({}))

    def test_an_open_round_without_a_branch_stops(self) -> None:
        record = {key: value for key, value in OPEN.items() if key != "branch"}
        with self.assertRaises(SystemExit) as caught:
            freeze.status(record)
        self.assertIn("no branch", str(caught.exception))

    def test_a_missing_file_reads_as_no_freeze(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(freeze.load(Path(folder) / "freeze.json"), {})

    def test_a_broken_file_stops_and_names_itself(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "freeze.json"
            path.write_text("{", encoding="utf-8")
            with self.assertRaises(SystemExit) as caught:
                freeze.load(path)
        self.assertIn("not valid JSON", str(caught.exception))


class TheCheck(unittest.TestCase):
    def test_a_coding_change_waits_on_the_testing_branch(self) -> None:
        said = freeze.problems(["docs/release.md", "apps/web/src/Schedule.tsx"], OPEN)
        text = "\n".join(said)
        self.assertIn("testing/0.2.5", text)
        self.assertIn("SCRUM-1247", text)
        self.assertIn("0.2.5-2aa8418", text)
        self.assertIn("apps/web/src/Schedule.tsx", text)
        self.assertIn("freeze-exception", text)

    def test_a_coding_change_on_develop_does_not_wait(self) -> None:
        files = ["apps/web/src/Schedule.tsx"]
        self.assertEqual(freeze.problems(files, OPEN, "develop"), [])

    def test_a_coding_change_on_the_frozen_branch_waits(self) -> None:
        files = ["apps/web/src/Schedule.tsx"]
        self.assertTrue(freeze.problems(files, OPEN, "testing/0.2.5"))

    def test_a_closed_round_still_freezes_until_cut(self) -> None:
        files = ["apps/web/src/Schedule.tsx"]
        self.assertTrue(freeze.problems(files, CLOSED_ROUND, "testing/0.2.5"))

    def test_a_docs_or_non_coding_change_passes(self) -> None:
        files = ["docs/manual-checks.md", "apps/web/src/Schedule.test.tsx"]
        self.assertEqual(freeze.problems(files, OPEN), [])

    def test_no_round_lets_everything_pass(self) -> None:
        self.assertEqual(freeze.problems(["apps/web/src/Schedule.tsx"], CLOSED), [])

    def run_main(self, argv: list[str], record: dict, env: dict | None = None) -> tuple[int, str, str]:
        with tempfile.TemporaryDirectory() as folder:
            path = a_record(folder, record)
            out, err = io.StringIO(), io.StringIO()
            with mock.patch.object(freeze, "FREEZE", path), redirect_stdout(out), redirect_stderr(err):
                with mock.patch.dict("os.environ", env or {}, clear=False):
                    code = freeze.main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_status_prints_the_open_round(self) -> None:
        code, out, _ = self.run_main([], OPEN)
        self.assertEqual(code, 0)
        self.assertIn("SCRUM-1247", out)
        self.assertIn("testing/0.2.5", out)

    def test_the_command_fails_a_coding_file_and_names_it(self) -> None:
        code, _, err = self.run_main(["check", "--files", "apps/web/src/Schedule.tsx"], OPEN)
        self.assertEqual(code, 1)
        self.assertIn("apps/web/src/Schedule.tsx", err)

    def test_the_command_passes_a_docs_file(self) -> None:
        code, out, _ = self.run_main(["check", "--files", "docs/release.md"], OPEN)
        self.assertEqual(code, 0)
        self.assertIn("freeze check OK", out)

    def test_the_command_passes_a_coding_file_on_a_develop_base(self) -> None:
        code, out, _ = self.run_main(
            ["check", "--files", "apps/web/src/Schedule.tsx", "--base-branch", "develop"], OPEN
        )
        self.assertEqual(code, 0)
        self.assertIn("develop is open for code", out)

    def test_the_command_reads_the_base_branch_from_the_environment(self) -> None:
        code, out, _ = self.run_main(
            ["check", "--files", "apps/web/src/Schedule.tsx"], OPEN, {"FREEZE_BASE_BRANCH": "develop"}
        )
        self.assertEqual(code, 0)
        self.assertIn("not the frozen testing branch", out)

    def test_the_command_blocks_a_coding_file_on_the_testing_branch_base(self) -> None:
        code, _, err = self.run_main(
            ["check", "--files", "apps/web/src/Schedule.tsx", "--base-branch", "testing/0.2.5"], OPEN
        )
        self.assertEqual(code, 1)
        self.assertIn("testing/0.2.5", err)

    def test_the_exception_flag_and_label_let_one_coding_change_through(self) -> None:
        code, out, _ = self.run_main(
            ["check", "--files", "apps/web/src/Schedule.tsx", "--exception"], OPEN
        )
        self.assertEqual(code, 0)
        self.assertIn("freeze exception", out)
        code, out, _ = self.run_main(
            ["check", "--files", "apps/web/src/Schedule.tsx"], OPEN, {"FREEZE_EXCEPTION": "1"}
        )
        self.assertEqual(code, 0)
        self.assertIn("freeze exception", out)

    def test_the_exception_does_nothing_when_no_round_is_open(self) -> None:
        code, out, _ = self.run_main(
            ["check", "--files", "apps/web/src/Schedule.tsx"], CLOSED, {"FREEZE_EXCEPTION": "1"}
        )
        self.assertEqual(code, 0)
        self.assertIn("not frozen", out)
        self.assertNotIn("freeze exception", out)

    def test_check_needs_a_base_or_a_file_list(self) -> None:
        code, _, err = self.run_main(["check"], OPEN)
        self.assertEqual(code, 2)
        self.assertIn("usage:", err)

    def test_an_unknown_command_is_a_usage(self) -> None:
        code, _, err = self.run_main(["fly"], OPEN)
        self.assertEqual(code, 2)
        self.assertIn("usage:", err)

    def test_the_workflow_passes_the_pull_request_base_branch(self) -> None:
        workflow = (Path(__file__).resolve().parents[2] / ".github/workflows/rules.yml").read_text(
            encoding="utf-8"
        )
        self.assertIn("FREEZE_BASE_BRANCH", workflow)
        self.assertIn("github.event.pull_request.base.ref", workflow)
        self.assertIn('--base-branch "$FREEZE_BASE_BRANCH"', workflow)


if __name__ == "__main__":
    unittest.main()
