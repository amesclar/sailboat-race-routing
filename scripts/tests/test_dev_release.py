"""The release tag's message (SCRUM-1057): a version's section ends at the next version.

`./dev release` reads one section of `docs/release-notes.md` and makes it the tag's message. The notes
put `## Features` and `## Fixes` at the same level as the version heading, so a section that ended at
any `##` would stop before its `Review:` line and the tag would be refused. This holds the program
`dev` runs, taken from `dev` itself, so a drift in either place fails here.
"""

from __future__ import annotations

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


if __name__ == "__main__":
    unittest.main()
