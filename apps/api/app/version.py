"""The build stamp: the product version plus the commit the build came from.

One stamp for the whole stack. `VERSION` is the source of truth; the short commit makes every build
distinguishable, and `-dirty` marks a tree edited after that commit. The web build computes the same
string in `apps/web/vite.config.ts`, and `tests/test_version.py` keeps the two manifests in step.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

# In the repository this is <root>/VERSION, four levels above app/version.py. The image copies only
# app/, so the tree is shallower there: no file, and the stamp comes from APP_VERSION instead.
_PARENTS = Path(__file__).resolve().parents
VERSION_FILE: Path | None = _PARENTS[3] / "VERSION" if len(_PARENTS) > 3 else None
UNKNOWN_SHA = "unknown"
DEFAULT_VERSION = "0.0.0"


def read_version() -> str:
    """Return the declared version: `APP_VERSION`, else `VERSION`, else the smallest release."""
    declared = os.environ.get("APP_VERSION", "").strip()
    if declared:
        return declared
    if VERSION_FILE is None:
        return DEFAULT_VERSION
    try:
        return VERSION_FILE.read_text(encoding="utf-8").strip()
    except OSError:
        return DEFAULT_VERSION


def format_stamp(version: str, sha: str, dirty: bool = False) -> str:
    """Return `<version>-<short sha>`, with `-dirty` when the tree was edited after the commit."""
    return f"{version}-{sha}{'-dirty' if dirty else ''}"


def _git(*arguments: str) -> str | None:
    """Return a git command's trimmed output, or None when git is missing or the command fails."""
    try:
        completed = subprocess.run(
            ["git", *arguments],
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError:
        return None
    if completed.returncode != 0:
        return None
    return completed.stdout.strip() or None


def build_stamp() -> str:
    """Return the stamp for this build.

    `APP_BUILD_SHA` is how an image build, which has no repository, names its commit. On a host the
    commit comes from git, and a tree with uncommitted changes says so.
    """
    sha = os.environ.get("APP_BUILD_SHA", "").strip()
    dirty = False
    if not sha:
        sha = _git("rev-parse", "--short", "HEAD") or UNKNOWN_SHA
        dirty = _git("status", "--porcelain") is not None
    return format_stamp(read_version(), sha, dirty)
