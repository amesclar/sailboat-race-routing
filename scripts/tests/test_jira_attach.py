"""`scripts/jira-attach.sh` uploads a list of files to one Jira ticket (SCRUM-1459).

A stub `curl` on PATH records the upload calls, so no test reaches Jira. The script reads
`~/Downloads` from HOME and the three Jira variables from the environment.
"""

from __future__ import annotations

import os
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "jira-attach.sh"

STUB_CURL = """#!/usr/bin/env bash
printf '%s\\n' "$*" >> "$CURL_LOG"
"""


class JiraAttachTest(unittest.TestCase):
    def setUp(self) -> None:
        self.home = Path(tempfile.mkdtemp())
        self.downloads = self.home / "Downloads"
        self.downloads.mkdir()
        self.bin = Path(tempfile.mkdtemp())
        self.log = self.home / "curl.log"
        curl = self.bin / "curl"
        curl.write_text(STUB_CURL, encoding="utf-8")
        curl.chmod(curl.stat().st_mode | stat.S_IEXEC)

    def run_script(self, *args: str) -> subprocess.CompletedProcess[str]:
        env = {
            **os.environ,
            "HOME": str(self.home),
            "CURL_LOG": str(self.log),
            "PATH": f"{self.bin}:{os.environ['PATH']}",
            "JIRA_DOMAIN": "example.atlassian.net",
            "JIRA_EMAIL": "tester@example.com",
            "JIRA_API_TOKEN": "token",
        }
        return subprocess.run(
            ["bash", str(SCRIPT), *args], env=env, capture_output=True, text=True, check=False
        )

    def uploads(self) -> list[str]:
        if not self.log.exists():
            return []
        return [line for line in self.log.read_text(encoding="utf-8").splitlines() if line]

    def test_one_file_still_uploads_once(self) -> None:
        (self.downloads / "one.png").write_text("x", encoding="utf-8")

        result = self.run_script("SCRUM-1", "one.png")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len(self.uploads()), 1)
        self.assertIn(f"/Downloads/one.png", self.uploads()[0])
        self.assertIn(f"Uploaded {self.downloads / 'one.png'} to SCRUM-1.", result.stdout)

    def test_separate_arguments_upload_each_file(self) -> None:
        (self.downloads / "one.png").write_text("x", encoding="utf-8")
        (self.downloads / "two.png").write_text("x", encoding="utf-8")

        result = self.run_script("SCRUM-1", "one.png", "two.png")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len(self.uploads()), 2)
        self.assertIn("one.png", self.uploads()[0])
        self.assertIn("two.png", self.uploads()[1])
        self.assertIn(f"Uploaded {self.downloads / 'two.png'} to SCRUM-1.", result.stdout)

    def test_a_comma_separated_list_with_spaces_uploads_each_file(self) -> None:
        (self.downloads / "one.png").write_text("x", encoding="utf-8")
        (self.downloads / "two.png").write_text("x", encoding="utf-8")

        result = self.run_script("SCRUM-1", "one.png, two.png")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len(self.uploads()), 2)
        self.assertIn("one.png", self.uploads()[0])
        self.assertIn("two.png", self.uploads()[1])

    def test_a_missing_file_stops_before_any_upload(self) -> None:
        (self.downloads / "one.png").write_text("x", encoding="utf-8")

        result = self.run_script("SCRUM-1", "one.png", "missing.png")

        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.uploads(), [])
        self.assertIn(f"File not found at {self.downloads / 'missing.png'}", result.stderr)

    def test_no_file_refuses_with_usage(self) -> None:
        result = self.run_script("SCRUM-1")

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Usage:", result.stderr)


if __name__ == "__main__":
    unittest.main()
