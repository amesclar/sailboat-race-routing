"""`./dev version` (SCRUM-982): the version in `VERSION` against the one the page serves.

The command asks two `/health` endpoints and reads the checkout's commit, so the suite runs it in a
throwaway repository with a stand-in `curl`: what is under test is the sentence a tester reads and
the exit code, not that a stack is up.

The repository is three files and a commit. It needs no stack, no network and no node_modules.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DECLARED = "0.2.3"
STAND_IN_CURL = """#!/bin/sh
if [ -n "$STAND_IN_EMPTY" ]; then
  exit 7
fi
case "$*" in
  *5173*) stamp=${STAND_IN_PAGE:-$STAND_IN_STAMP} ;;
  *) stamp=$STAND_IN_STAMP ;;
esac
printf '{"status":"ok","version":"%s"}' "$stamp"
"""


class TheDevVersion(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.repository = Path(self.directory.name)
        for name in ("dev", "VERSION"):
            shutil.copy(ROOT / name, self.repository / name)
        (self.repository / "VERSION").write_text(f"{DECLARED}\n", encoding="utf-8")
        self.git("init", "-q")
        self.git("add", ".")
        self.git("-c", "user.name=Test", "-c", "user.email=test@example.org", "commit", "-qm", "base")

        tools = self.repository / "bin"
        tools.mkdir()
        curl = tools / "curl"
        curl.write_text(STAND_IN_CURL)
        curl.chmod(0o755)
        self.tools = tools
        self.sha = self.git("rev-parse", "--short", "HEAD").strip()

    def git(self, *arguments: str) -> str:
        return subprocess.run(
            ["git", "-C", str(self.repository), *arguments],
            capture_output=True,
            text=True,
            check=True,
        ).stdout

    def checked(self, stamp: str | None = None, page: str | None = None, empty: bool = False):
        env = {
            "PATH": f"{self.tools}{os.pathsep}{os.environ['PATH']}",
            "HOME": str(self.repository),
            "STAND_IN_STAMP": stamp or f"{DECLARED}-{self.sha}",
        }
        if page is not None:
            env["STAND_IN_PAGE"] = page
        if empty:
            env["STAND_IN_EMPTY"] = "1"
        return subprocess.run(
            ["/bin/sh", "dev", "version"],
            cwd=self.repository,
            capture_output=True,
            text=True,
            env=env,
        )

    def test_the_file_and_the_served_stamp_agree(self) -> None:
        completed = self.checked()

        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertIn(f"version file: {DECLARED}", completed.stdout)
        self.assertIn(f"version api:  {DECLARED}-{self.sha}", completed.stdout)
        self.assertIn(f"version page: {DECLARED}-{self.sha}", completed.stdout)
        self.assertIn(self.sha, completed.stdout.split("checkout:")[1])
        self.assertIn("agree", completed.stdout)

    def test_a_stack_from_another_commit_is_refused(self) -> None:
        """The round must not record a result against a version the page does not show."""
        completed = self.checked(stamp="0.2.2-0ldc0de")

        self.assertEqual(completed.returncode, 1)
        self.assertIn("0.2.2-0ldc0de", completed.stderr)
        self.assertIn(f"'{DECLARED}-{self.sha}'", completed.stderr)
        self.assertIn("./dev reset", completed.stderr)

    def test_a_page_that_names_another_stamp_is_refused(self) -> None:
        completed = self.checked(page="0.2.3-feed123")

        self.assertEqual(completed.returncode, 1)
        self.assertIn("the page's /health says '0.2.3-feed123'", completed.stderr)

    def test_a_stopped_stack_names_the_port_it_could_not_reach(self) -> None:
        completed = self.checked(empty=True)

        self.assertEqual(completed.returncode, 1)
        self.assertIn("no answer on http://127.0.0.1:8000/health", completed.stdout)
        self.assertIn("no answer on http://localhost:5173/health", completed.stdout)
        self.assertIn("./dev up", completed.stdout)


if __name__ == "__main__":
    unittest.main()
