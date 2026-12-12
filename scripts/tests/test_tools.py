"""Tests for the pin check (SCRUM-700).

The `tools pin` job refetches every tagged file, which needs the network. These tests cover the half
that does not: the copy against the pin, the pin against the tag, and a lock that does not have the
shape the script reads. They run in `./dev verify` and in the `tools tests` job.
"""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import sys
import tempfile
import unittest
from collections.abc import Callable
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import tools  # noqa: E402 - the script is imported once its own directory is on the path

SOURCE = b'export function barbFeatures(speedKnots: number) {}\n'


def sha(data: bytes) -> str:
    """The sha256 the pin stores."""
    return hashlib.sha256(data).hexdigest()


def group(
    name: str = "chart-render",
    repo: str = "amesclar/wind-map",
    tag: str = "chart-render-v0.1.0",
    files: tuple[tools.FilePin, ...] = (),
) -> tools.Group:
    """A group shaped like the one SCRUM-697 fills."""
    return tools.Group(name=name, repo=repo, tag=tag, files=files)


def pin(dest: str = "apps/web/src/vendor/chart-render/windBarb.ts") -> tools.FilePin:
    """A file row pointing at the bytes above."""
    return tools.FilePin(
        dest=dest, path="packages/chart-render/src/windBarb.ts", sha256=sha(SOURCE)
    )


class CheckCase(unittest.TestCase):
    """A temporary repository root, so a test never edits a copy that ships."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        patcher = mock.patch.object(tools, "ROOT", self.root)
        patcher.start()
        self.addCleanup(patcher.stop)

    def copy(self, dest: str = "apps/web/src/vendor/chart-render/windBarb.ts") -> Path:
        """Write the pinned bytes where the row says they live."""
        written = self.root / dest
        written.parent.mkdir(parents=True, exist_ok=True)
        written.write_bytes(SOURCE)
        return written

    def run_check(
        self, groups: tuple[tools.Group, ...], fetch_file: Callable[..., bytes] | None = None
    ) -> tuple[int, str]:
        """The problem count and everything the check printed."""
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed):
            problems = tools.check(lock=groups, fetch_file=fetch_file)
        return problems, printed.getvalue()

    def write_lock(self, document: object) -> Path:
        """A lockfile at the temporary root, whatever shape the test wants to refuse."""
        path = self.root / "tools.lock"
        path.write_text(json.dumps(document), encoding="utf-8")
        return path


class ShippedCopies(unittest.TestCase):
    """The real tree, so the shipped lock is the one under test."""

    def test_the_copies_this_repository_ships_are_their_pins(self) -> None:
        # The untouched case: every vendored file here is the bytes its row pinned.
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed):
            problems = tools.check(fetch_file=None)
        self.assertEqual(problems, 0, printed.getvalue())
        self.assertIn("feedback:apps/api/feedback/api/router.py: ok", printed.getvalue())


class CopyAgainstPin(CheckCase):
    def test_a_deliberately_edited_copy_fails_its_pin(self) -> None:
        written = self.copy()
        written.write_bytes(SOURCE + b"// patched\n")
        problems, printed = self.run_check((group(files=(pin(),)),))
        self.assertEqual(problems, 1)
        self.assertIn("is not the pinned bytes", printed)

    def test_a_missing_copy_is_reported(self) -> None:
        problems, printed = self.run_check((group(files=(pin(),)),))
        self.assertEqual(problems, 1)
        self.assertIn("is missing", printed)


class PinAgainstTag(CheckCase):
    def test_a_copy_is_the_bytes_its_tag_still_has(self) -> None:
        self.copy()
        seen: list[tuple[str, str, str]] = []

        def fetch_file(repo: str, tag: str, path: str) -> bytes:
            seen.append((repo, tag, path))
            return SOURCE

        problems, printed = self.run_check((group(files=(pin(),)),), fetch_file)
        self.assertEqual(problems, 0, printed)
        self.assertEqual(
            seen,
            [("amesclar/wind-map", "chart-render-v0.1.0", "packages/chart-render/src/windBarb.ts")],
        )

    def test_a_tag_that_no_longer_hashes_to_the_pin_is_reported(self) -> None:
        self.copy()
        problems, printed = self.run_check(
            (group(files=(pin(),)),), lambda repo, tag, path: b"moved\n"
        )
        self.assertEqual(problems, 1)
        self.assertIn("no longer hashes to the pinned value", printed)

    def test_a_tag_that_cannot_be_fetched_is_reported(self) -> None:
        self.copy()

        def refuse(repo: str, tag: str, path: str) -> bytes:
            raise OSError("404")

        problems, printed = self.run_check((group(files=(pin(),)),), refuse)
        self.assertEqual(problems, 1)
        self.assertIn("could not fetch amesclar/wind-map@chart-render-v0.1.0", printed)


class TheLockfile(CheckCase):
    def test_a_new_group_is_a_row_not_a_change_to_the_script(self) -> None:
        # SCRUM-697 fills this group: the same script reads and checks a second repository's set.
        self.copy()
        filled = group(files=(pin(),))
        self.assertEqual(self.run_check((filled,), None)[0], 0)

    def test_the_chart_render_set_is_declared_with_its_source(self) -> None:
        declared = {loaded.name: loaded for loaded in tools.load()}
        self.assertIn("chart-render", declared)
        self.assertEqual(declared["chart-render"].repo, "amesclar/wind-map")
        self.assertEqual(declared["chart-render"].tag, "chart-render-v0.1.0")
        # SCRUM-697 delivers the five modules the planner draws its glyphs and legend from.
        self.assertEqual(
            [row.dest for row in declared["chart-render"].files],
            [
                "apps/web/src/vendor/chart-render/currentTiers.ts",
                "apps/web/src/vendor/chart-render/units.ts",
                "apps/web/src/vendor/chart-render/waveTiers.ts",
                "apps/web/src/vendor/chart-render/windBarb.ts",
                "apps/web/src/vendor/chart-render/windColorScale.ts",
            ],
        )
        self.assertEqual(
            [row.path for row in declared["chart-render"].files],
            [
                "packages/chart-render/src/currentTiers.ts",
                "packages/chart-render/src/units.ts",
                "packages/chart-render/src/waveTiers.ts",
                "packages/chart-render/src/windBarb.ts",
                "packages/chart-render/src/windColorScale.ts",
            ],
        )

    def test_a_group_with_no_files_is_declared_and_not_a_failure(self) -> None:
        problems, printed = self.run_check((group(),))
        self.assertEqual(problems, 0)
        self.assertIn("declared, no files pinned yet", printed)

    def test_a_group_without_a_tag_is_refused_by_name(self) -> None:
        path = self.write_lock({"groups": {"chart-render": {"repo": "amesclar/wind-map"}}})
        with self.assertRaises(tools.LockError) as raised:
            tools.load(path)
        self.assertIn("'tag'", str(raised.exception))

    def test_a_group_without_a_repo_is_refused_by_name(self) -> None:
        path = self.write_lock({"groups": {"chart-render": {"tag": "v1", "files": {}}}})
        with self.assertRaises(tools.LockError) as raised:
            tools.load(path)
        self.assertIn("'repo'", str(raised.exception))

    def test_a_row_without_a_sha256_is_refused_by_name(self) -> None:
        path = self.write_lock(
            {
                "groups": {
                    "chart-render": {
                        "repo": "amesclar/wind-map",
                        "tag": "chart-render-v0.1.0",
                        "files": {"apps/web/src/vendor/chart-render/a.ts": {"path": "a.ts"}},
                    }
                }
            }
        )
        with self.assertRaises(tools.LockError) as raised:
            tools.load(path)
        self.assertIn("'sha256'", str(raised.exception))

    def test_a_sha256_that_is_not_a_sha256_is_refused(self) -> None:
        path = self.write_lock(
            {
                "groups": {
                    "chart-render": {
                        "repo": "amesclar/wind-map",
                        "tag": "chart-render-v0.1.0",
                        "files": {
                            "apps/web/src/vendor/chart-render/a.ts": {
                                "path": "a.ts",
                                "sha256": "abc",
                            }
                        },
                    }
                }
            }
        )
        with self.assertRaises(tools.LockError) as raised:
            tools.load(path)
        self.assertIn("'sha256'", str(raised.exception))

    def test_a_dest_that_leaves_the_repository_is_refused(self) -> None:
        path = self.write_lock(
            {
                "groups": {
                    "chart-render": {
                        "repo": "amesclar/wind-map",
                        "tag": "chart-render-v0.1.0",
                        "files": {"../outside.ts": {"path": "a.ts", "sha256": sha(b"")}},
                    }
                }
            }
        )
        with self.assertRaises(tools.LockError) as raised:
            tools.load(path)
        self.assertIn("'dest'", str(raised.exception))

    def test_a_lock_without_groups_is_refused(self) -> None:
        path = self.write_lock({})
        with self.assertRaises(tools.LockError) as raised:
            tools.load(path)
        self.assertIn("'groups'", str(raised.exception))

    def test_main_refuses_anything_but_check(self) -> None:
        self.assertEqual(tools.main([]), 2)
        self.assertEqual(tools.main(["add"]), 2)


if __name__ == "__main__":
    unittest.main()
