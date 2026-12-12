"""The stamp command line (SCRUM-713).

`./dev` calls `--sha` for the variable every loop exports, so these tests hold the two shapes it
prints and the refusal that keeps a typo from starting an app with an empty stamp.
"""

from __future__ import annotations

import contextlib
import io
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import stamp  # noqa: E402 - the script is imported once its own directory is on the path

ROOT = Path(__file__).resolve().parents[2]
DECLARED = (ROOT / "VERSION").read_text(encoding="utf-8").strip()


class TheStamp(unittest.TestCase):
    def run_stamp(self, *arguments: str) -> tuple[int, str, str]:
        printed = io.StringIO()
        errors = io.StringIO()
        with contextlib.redirect_stdout(printed), contextlib.redirect_stderr(errors):
            code = stamp.main(list(arguments))
        return code, printed.getvalue().strip(), errors.getvalue().strip()

    def test_prints_the_version_and_the_commit_in_this_repository(self) -> None:
        code, out, _ = self.run_stamp()
        self.assertEqual(code, 0)
        # `<VERSION>-<short sha>`, with -dirty only when the tree is edited after the commit.
        self.assertRegex(out, rf"^{re.escape(DECLARED)}-[0-9a-f]{{7,}}-?(dirty)?$")

    def test_prints_the_sha_alone_for_the_shell(self) -> None:
        code, out, _ = self.run_stamp("--sha")
        self.assertEqual(code, 0)
        self.assertRegex(out, r"^[0-9a-f]{7,}$")

    def test_the_sha_is_the_one_git_names_here(self) -> None:
        from app import version

        self.assertEqual(self.run_stamp("--sha")[1], version.build_sha())

    def test_refuses_anything_else(self) -> None:
        for arguments in (["--version"], ["sha"], ["--sha", "extra"]):
            code, out, errors = self.run_stamp(*arguments)
            self.assertEqual(code, 2, arguments)
            self.assertEqual(out, "")
            self.assertIn("usage: python3 scripts/stamp.py", errors)


if __name__ == "__main__":
    unittest.main()
