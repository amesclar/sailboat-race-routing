"""Tests for the manual test pre-flight check (SCRUM-1414)."""

from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import preflight  # noqa: E402
import testdata  # noqa: E402

DEV_HELP = """usage: ./dev <command>

  checks   print a section
  preflight check a round's keys
  data     list or load test data
  reset    pull the freeze branch
  version  compare the version
  down     stop everything
TEXT
"""

START = """## Every test plan starts here

**The round tests a `testing/<version>` branch; `develop` stays open for code.**

Run:

```sh
./dev down -v; ./dev reset; ./dev version
```
"""


def section(key: str, *, label: str = "Imported from one.gpx", loads: str = "one",
            action: str = "Press **Plan Setup** on the run page.",
            expected: str = "The Plan Setup modal is open.",
            extra: str = "") -> str:
    load_line = f"Then run `./dev data load {loads}`; the load prints the GPX path.\n" if loads else ""
    setup = f"**System setup:** `{label}`. Start the stack with `./dev down -v; ./dev reset; ./dev version`. {load_line}"
    return (
        f"\n## {key} — the check\n\n"
        f"**Goal:** Show the check works.\n\n"
        f"{setup}\n"
        f"**Initial app state:** Open the run page on 5173.\n\n"
        f"1. **The check.**\n   **Action:** {action}\n   **Expected:** {expected}\n{extra}\n"
    )


def entry(identifier: str = "one", *, label: str = "Imported from one.gpx",
          tickets: list[str] | None = None) -> testdata.Set:
    return testdata.Set({"id": identifier, "kind": "course", "label": label,
                         "tickets": tickets if tickets is not None else ["SCRUM-1"],
                         "proves": "The check works.", "files": []})


class PreflightCase(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.base = Path(self.directory.name)
        self.dev = self.base / "dev"
        self.dev.write_text(DEV_HELP, encoding="utf-8")
        self.pool = self.base / "manual-rounds.json"
        self.pool.write_text(json.dumps({"rounds": []}), encoding="utf-8")

    def run_preflight(self, page: str, *arguments: str, manifest: list[testdata.Set] | None = None,
                      manifest_problems: list[str] | None = None,
                      pool: str | None = None) -> tuple[int, str]:
        page_path = self.base / "manual-checks.md"
        page_path.write_text(START + page, encoding="utf-8")
        if pool is not None:
            self.pool.write_text(pool, encoding="utf-8")
        out = io.StringIO()
        with redirect_stdout(out):
            code = preflight.main(
                list(arguments), page=page_path, pool=self.pool, dev=self.dev,
                manifest=manifest if manifest is not None else [entry()],
                manifest_problems=manifest_problems if manifest_problems is not None else [],
            )
        return code, out.getvalue()

    def test_a_ready_key_passes(self) -> None:
        code, said = self.run_preflight(section("SCRUM-1"))
        self.assertEqual(code, 0, said)
        self.assertIn("SCRUM-1: PASS", said)
        self.assertIn("1 keys, 0 finding(s)", said)

    def test_a_missing_set_fails(self) -> None:
        code, said = self.run_preflight(section("SCRUM-1"), manifest=[])
        self.assertEqual(code, 1)
        self.assertIn("set 'one' is not in fixtures/data/manifest.json", said)

    def test_a_set_must_list_the_key(self) -> None:
        code, said = self.run_preflight(section("SCRUM-1"), manifest=[entry(tickets=["SCRUM-2"])])
        self.assertEqual(code, 1)
        self.assertIn("does not list SCRUM-1 in its tickets", said)

    def test_a_key_that_needs_no_set_says_so(self) -> None:
        page = section("SCRUM-1", loads="", label="none")
        page = page.replace("**System setup:** `none`.", "**System setup:** This check needs no test data set.")
        page = page.replace(" Start the stack", " Start the stack")
        code, said = self.run_preflight(page, manifest=[])
        self.assertEqual(code, 0, said)

    def test_a_step_with_no_data_fails(self) -> None:
        page = section("SCRUM-1").replace("Then run `./dev data load one`; the load prints the GPX path.\n", "")
        code, said = self.run_preflight(page)
        self.assertEqual(code, 1)
        self.assertIn("no set is loaded", said)

    def test_label_must_match_the_loaded_set(self) -> None:
        code, said = self.run_preflight(section("SCRUM-1", label="Imported from other.gpx"))
        self.assertEqual(code, 1)
        self.assertIn("does not match a loaded set", said)

    def test_manifest_problem_is_reported(self) -> None:
        code, said = self.run_preflight(section("SCRUM-1"), manifest_problems=["one: missing file"])
        self.assertEqual(code, 1)
        self.assertIn("data: manifest: one: missing file", said)

    def test_each_step_needs_action_and_expected(self) -> None:
        page = section("SCRUM-1")
        broken = page.replace(
            "1. **The check.**\n   **Action:** Press **Plan Setup** on the run page.\n   **Expected:** The Plan Setup modal is open.",
            "1. **The check.**\n   **Action:** Do it.\n   **Expected:** Something happens.",
        )
        code, said = self.run_preflight(broken)
        self.assertEqual(code, 1)
        self.assertIn("Action names no screen, fold, button or field", said)

        missing = page.replace("   **Expected:** The Plan Setup modal is open.\n", "")
        code, said = self.run_preflight(missing)
        self.assertEqual(code, 1)
        self.assertIn("step 1 has no **Expected:**", said)

    def test_missing_setup_and_state_are_execution_findings(self) -> None:
        page = section("SCRUM-1").replace("**Initial app state:** Open the run page on 5173.\n", "")
        code, said = self.run_preflight(page)
        self.assertEqual(code, 1)
        self.assertIn("no Initial app state line", said)

    def test_unknown_dev_command_fails(self) -> None:
        page = section("SCRUM-1", action="Press **Plan Setup** and run `./dev nope`.")
        code, said = self.run_preflight(page)
        self.assertEqual(code, 1)
        self.assertIn("names './dev nope', which help does not list", said)

    def test_stale_branch_and_old_freeze_model_fail(self) -> None:
        page = section("SCRUM-1", action="Run `git switch develop` on the page and press **Plan Setup**.")
        code, said = self.run_preflight(page)
        self.assertEqual(code, 1)
        self.assertIn("names a bare develop branch operation", said)

        page = section("SCRUM-1").replace(
            "Start the stack with `./dev down -v; ./dev reset; ./dev version`.",
            "Develop is frozen while this round is open. Run `git pull` and pull develop.",
        )
        code, said = self.run_preflight(page)
        self.assertEqual(code, 1)
        self.assertIn("names the old develop-freeze model", said)
        self.assertIn("names a bare develop branch operation", said)

    def test_duplicate_validation_is_reported_with_owner_and_trim(self) -> None:
        page = section("SCRUM-1") + section("SCRUM-2")
        manifest = [entry(tickets=["SCRUM-1", "SCRUM-2"])]
        code, said = self.run_preflight(page, "SCRUM-1", "SCRUM-2", manifest=manifest)
        self.assertEqual(code, 1)
        self.assertIn("overlap: SCRUM-1 step 1 and SCRUM-2 step 1 ask the same validation", said)
        self.assertIn("keep it in SCRUM-1 and trim step 1 from SCRUM-2", said)

    def test_round_selects_its_keys(self) -> None:
        pool = json.dumps({"rounds": [{"key": "SCRUM-100", "title": "Round", "groups": [
            {"name": "One", "items": [{"key": "SCRUM-2"}, {"key": "SCRUM-1"}]}
        ]}]})
        other = section("SCRUM-2", action="Press **Plan Results** on the run page.",
                        expected="The schedule drawer opens.")
        page = section("SCRUM-1") + other
        manifest = [entry(tickets=["SCRUM-1", "SCRUM-2"])]
        code, said = self.run_preflight(page, "--round", "scrum-100", manifest=manifest, pool=pool)
        self.assertEqual(code, 0, said)
        self.assertLess(said.index("SCRUM-2: PASS"), said.index("SCRUM-1: PASS"))

    def test_unknown_round_is_usage_error(self) -> None:
        (self.base / "manual-checks.md").write_text(START, encoding="utf-8")
        out = io.StringIO()
        with redirect_stdout(out):
            code = preflight.main(["--round", "SCRUM-999"], page=self.base / "manual-checks.md",
                                  pool=self.pool, dev=self.dev, manifest=[], manifest_problems=[])
        self.assertEqual(code, 2)

    def test_key_with_no_heading_fails(self) -> None:
        code, said = self.run_preflight(section("SCRUM-1"), "SCRUM-99")
        self.assertEqual(code, 1)
        self.assertIn("SCRUM-99: FAIL", said)
        self.assertIn("no heading names this key", said)

    def test_dev_help_lists_preflight_and_core_commands(self) -> None:
        commands = preflight.dev_commands((ROOT / "dev").read_text(encoding="utf-8"))
        for command in ("preflight", "checks", "data", "reset", "version", "down", "up", "steps"):
            self.assertIn(command, commands)

    def test_docs_and_help_agree_on_preflight(self) -> None:
        for name in ("manual-test-steps.md", "test-data.md"):
            text = (ROOT / "docs" / name).read_text(encoding="utf-8")
            self.assertIn("./dev preflight", text, name)
        self.assertIn("./dev preflight --round", (ROOT / "dev").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
