"""`./dev deploy` (SCRUM-774): the stamp comes from the checkout, and a bad revision fails the run.

The command is three `gcloud` calls and two `curl`s, so the suite runs it against stand-ins that
record what they were handed. What is under test is which commit and image the script names — the
thing the paste-a-hash deploy got wrong — not that gcloud works.

The repository under test is a throwaway one: three files and a commit. That keeps the dirty-tree
refusal honest (a staged change in this checkout must not make the suite fail) and needs no network.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STAND_IN_GCLOUD = """#!/bin/sh
case "$*" in
  *"run services describe"*) echo "https://planner.test" ;;
  *) printf '%s\\n' "$*" >> "$GCLOUD_LOG" ;;
esac
"""
STAND_IN_CURL = """#!/bin/sh
case "$*" in
  */health) printf '{"status":"ok","version":"%s"}' "$STAND_IN_STAMP" ;;
  *) printf '<!doctype html><html><body>the planner</body></html>' ;;
esac
"""


class TheDevDeploy(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.repository = Path(self.directory.name)
        (self.repository / "deploy").mkdir()
        for name in ("dev", "VERSION"):
            shutil.copy(ROOT / name, self.repository / name)
        shutil.copy(ROOT / "deploy" / "cloudbuild.yaml", self.repository / "deploy" / "cloudbuild.yaml")
        self.git("init", "-q")
        self.git("add", ".")
        self.git("-c", "user.name=Test", "-c", "user.email=test@example.org", "commit", "-qm", "base")

        tools = self.repository / "bin"
        tools.mkdir()
        for name, script in (("gcloud", STAND_IN_GCLOUD), ("curl", STAND_IN_CURL)):
            path = tools / name
            path.write_text(script)
            path.chmod(0o755)
        self.tools = tools
        self.log = self.repository / "gcloud.log"
        self.version = (self.repository / "VERSION").read_text(encoding="utf-8").strip()
        self.sha = self.git("rev-parse", "--short", "HEAD").strip()

    def git(self, *arguments: str) -> str:
        return subprocess.run(
            ["git", "-C", str(self.repository), *arguments],
            capture_output=True,
            text=True,
            check=True,
        ).stdout

    def deployed(self, stamp: str | None = None) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["/bin/sh", "dev", "deploy"],
            cwd=self.repository,
            capture_output=True,
            text=True,
            env={
                "PATH": f"{self.tools}{os.pathsep}{os.environ['PATH']}",
                "HOME": str(self.repository),
                "GCLOUD_LOG": str(self.log),
                "STAND_IN_STAMP": stamp or f"{self.version}-{self.sha}",
            },
        )

    def test_the_stamp_is_the_commit_the_checkout_is_on(self) -> None:
        completed = self.deployed()

        self.assertEqual(completed.returncode, 0, completed.stderr)
        handed = self.log.read_text()
        self.assertIn(f"_SHA={self.sha}", handed)
        self.assertIn(f"planner/planner:{self.sha}", handed)
        # The override a bisect leaves behind would keep the image's entrypoint from starting.
        self.assertIn("--command=", handed)
        self.assertIn("LITESTREAM_BUCKET=route-planner-516903-planner-dev-data", handed)
        self.assertIn(f"{self.version}-{self.sha}", completed.stdout)

    def test_a_tracked_change_is_refused_before_anything_is_built(self) -> None:
        (self.repository / "VERSION").write_text("9.9.9\n", encoding="utf-8")

        completed = self.deployed()

        self.assertNotEqual(completed.returncode, 0)
        self.assertIn("tracked files differ from the commit", completed.stderr)
        self.assertFalse(self.log.exists())

    def test_a_revision_serving_another_build_fails_the_run(self) -> None:
        """A rollout that started something else is not a deploy of this commit."""
        completed = self.deployed(stamp="0.0.0-deadbee")

        self.assertNotEqual(completed.returncode, 0)
        self.assertIn("/health does not name", completed.stderr)


if __name__ == "__main__":
    unittest.main()
