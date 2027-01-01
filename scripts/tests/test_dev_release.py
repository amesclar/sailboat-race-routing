"""The release tag's message (SCRUM-1057): a version's section ends at the next version.

`./dev release` reads one section of `docs/release-notes.md` and makes it the tag's message. The notes
put `## Features` and `## Fixes` at the same level as the version heading, so a section that ended at
any `##` would stop before its `Review:` line and the tag would be refused. This holds the program
`dev` runs, taken from `dev` itself, so a drift in either place fails here.
"""

from __future__ import annotations

import json
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEV = ROOT / "dev"
AWK = re.compile(r"awk -v heading=\"## \$version\" '(?P<program>[^']+)'")

NOTES = """# Release notes

## 0.2.4

Built from `develop`.

## Features

- A crew can plan a leg.

## Fixes

- A fix.

Review: 2026-12-12 — clean

## 0.2.3

Built from `develop`.

## Features

- An older feature.

Review: 2026-12-10 — clean
"""


class TheSection(unittest.TestCase):
    def program(self) -> str:
        found = AWK.search(DEV.read_text(encoding="utf-8"))
        self.assertIsNotNone(found, "dev no longer carries the release's awk program")
        return found.group("program")

    def section(self, version: str = "0.2.4") -> str:
        with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8") as handle:
            handle.write(NOTES)
            name = handle.name
        self.addCleanup(Path(name).unlink)
        done = subprocess.run(
            ["awk", "-v", f"heading=## {version}", self.program(), name],
            capture_output=True,
            text=True,
            check=True,
        )
        return done.stdout

    def test_the_section_keeps_its_features_and_fixes(self) -> None:
        said = self.section()
        self.assertIn("## Features", said)
        self.assertIn("## Fixes", said)

    def test_the_section_reaches_its_review_line(self) -> None:
        self.assertIn("Review: 2026-12-12 — clean", self.section())

    def test_the_section_stops_at_the_next_version(self) -> None:
        said = self.section()
        self.assertNotIn("## 0.2.3", said)
        self.assertNotIn("An older feature", said)

    def test_the_oldest_section_runs_to_the_end(self) -> None:
        self.assertIn("Review: 2026-12-10 — clean", self.section("0.2.3"))


class TheReleaseBranch(unittest.TestCase):
    """SCRUM-1413: ./dev release accepts master or the testing branch in docs/freeze.json."""

    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.repository = Path(self.directory.name)
        (self.repository / "docs").mkdir()
        (self.repository / "dev").write_text((ROOT / "dev").read_text(encoding="utf-8"), encoding="utf-8")
        (self.repository / "VERSION").write_text("0.2.4\n", encoding="utf-8")
        (self.repository / "docs" / "release-notes.md").write_text(NOTES, encoding="utf-8")
        self.write_record({"round": None, "branch": "testing/0.2.4"})
        self.git("init", "-q")
        # An identity in the repository, not the machine: `./dev release` tags the commit and a
        # CI runner has no user name or email (SCRUM-1524).
        self.git("config", "user.name", "Test")
        self.git("config", "user.email", "test@example.org")
        self.git("add", ".")
        self.git("-c", "user.name=Test", "-c", "user.email=test@example.org", "commit", "-qm", "base")

    def git(self, *arguments: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["git", "-C", str(self.repository), *arguments],
            capture_output=True,
            text=True,
            check=True,
        )

    def write_record(self, record: dict) -> None:
        (self.repository / "docs" / "freeze.json").write_text(json.dumps(record), encoding="utf-8")

    def release(self) -> subprocess.CompletedProcess[str]:
        self.git("add", "docs/freeze.json")
        if self.git("status", "--porcelain").stdout.strip():
            self.git("-c", "user.name=Test", "-c", "user.email=test@example.org", "commit", "-qm", "record")
        return subprocess.run(
            ["/bin/sh", "dev", "release"],
            cwd=self.repository,
            capture_output=True,
            text=True,
        )

    def test_the_testing_branch_in_the_freeze_record_can_be_tagged(self) -> None:
        self.git("switch", "-c", "testing/0.2.4")
        done = self.release()
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("tagged v0.2.4-", done.stdout)
        self.assertTrue(self.git("tag", "-l", "v0.2.4-*").stdout.strip())

    def test_a_develop_branch_cannot_be_tagged(self) -> None:
        # The branch by name, not the machine's default branch (SCRUM-1524).
        self.git("switch", "-c", "develop")
        done = self.release()
        self.assertNotEqual(done.returncode, 0)
        self.assertIn("master or the testing branch", done.stderr)

    def test_an_open_round_must_be_cleared_before_the_tag(self) -> None:
        self.git("switch", "-c", "testing/0.2.4")
        self.write_record({"round": "SCRUM-999", "branch": "testing/0.2.4"})
        done = self.release()
        self.assertNotEqual(done.returncode, 0)
        self.assertIn("still has manual round SCRUM-999 open", done.stderr)


if __name__ == "__main__":
    unittest.main()
