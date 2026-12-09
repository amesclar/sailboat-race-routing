"""`./dev down` (SCRUM-897): the development pair goes with the production shape.

`web-dev` is defined only in `compose.dev.yaml`, so a `down` that loads `compose.yaml` alone has no
service to remove for it: the container stays up, holds 5173, and the next `./dev up` stops at its port
guard. The suite runs the script against a stand-in `docker` that records the arguments it was handed,
so what is under test is which files the command loads, not that Docker works.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STAND_IN_DOCKER = """#!/bin/sh
printf '%s\\n' "$*" >> "$DOCKER_LOG"
"""


class TheDevDown(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.repository = Path(self.directory.name)
        for name in ("dev", "compose.yaml", "compose.dev.yaml"):
            shutil.copy(ROOT / name, self.repository / name)
        tools = self.repository / "bin"
        tools.mkdir()
        self.docker = tools / "docker"
        self.docker.write_text(STAND_IN_DOCKER)
        self.docker.chmod(0o755)
        self.log = self.repository / "docker.log"
        self.environment = {
            "PATH": f"{tools}{os.pathsep}{os.environ['PATH']}",
            "HOME": str(self.repository),
            "DOCKER_LOG": str(self.log),
        }

    def run_dev(self) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["/bin/sh", "dev", "down"],
            cwd=self.repository,
            capture_output=True,
            text=True,
            env=self.environment,
        )

    def test_down_loads_both_compose_files(self) -> None:
        completed = self.run_dev()

        self.assertEqual(completed.returncode, 0, completed.stderr)
        handed = self.log.read_text()
        # Without compose.dev.yaml there is no `web-dev` service to remove, which is the bug.
        self.assertIn("compose.yaml", handed)
        self.assertIn("compose.dev.yaml", handed)
        self.assertIn("down", handed)

    def test_a_failing_stop_is_not_reported_as_success(self) -> None:
        self.docker.write_text("#!/bin/sh\nexit 3\n")
        self.docker.chmod(0o755)

        completed = self.run_dev()

        self.assertEqual(completed.returncode, 3)


if __name__ == "__main__":
    unittest.main()
