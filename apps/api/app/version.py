"""The build stamp: the product version plus the commit the build came from.

One stamp for the whole stack. `VERSION` is the source of truth; the short commit makes every build
distinguishable, and `-dirty` marks a tree edited after that commit. The web build computes the same
string in `apps/web/vite.config.ts`, and `tests/test_version.py` keeps the two manifests in step.

A repository beside the process is read whenever the stamp is asked for, so a dev server that
outlives a merge names the code it is serving instead of the code it started on. An image has no
repository and carries the stamp its build was given in `APP_VERSION` and `APP_BUILD_SHA`, so a
change beside it needs a rebuild.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

UNKNOWN_SHA = "unknown"
DEFAULT_VERSION = "0.0.0"
_GIT_DIR = ".git"
# The module's own directories, from app/ up to the root of the image or the repository.
_PARENTS = Path(__file__).resolve().parents


def repo_root(start: Path | None = None) -> Path | None:
    """Return the repository this module sits inside, or None in an image.

    The image copies only `app/`, so the walk finds no `.git`. The development container mounts
    the repository beside it (`compose.dev.yaml`), so the same walk finds it and the stamp follows a
    pull.
    """
    candidate = start or Path(__file__).resolve().parent
    for directory in (candidate, *candidate.parents):
        if (directory / _GIT_DIR).exists():
            return directory
    return None


_REPOSITORY = repo_root()
# In the repository this is <root>/VERSION. A tree shallower than the repository (the image copies
# app/ alone) has no file, and the stamp comes from APP_VERSION instead.
VERSION_FILE: Path | None = (
    _REPOSITORY / "VERSION"
    if _REPOSITORY is not None
    else (_PARENTS[3] / "VERSION" if len(_PARENTS) > 3 else None)
)


def read_version() -> str:
    """Return the declared version: the repository's `VERSION`, else `APP_VERSION`, else 0.0.0."""
    if VERSION_FILE is not None:
        try:
            declared = VERSION_FILE.read_text(encoding="utf-8").strip()
        except OSError:
            declared = ""
        if declared:
            return declared
    return os.environ.get("APP_VERSION", "").strip() or DEFAULT_VERSION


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
    """Return the stamp for the code this process is serving now.

    A repository is asked for its commit on every call, so a reload or a page refresh after a pull
    names the new code. An image has no repository: `APP_BUILD_SHA` names the commit its build was
    given, and a change to the code beside it needs a rebuild, which is what a release does.
    """
    if repo_root() is not None:
        sha = _git("rev-parse", "--short", "HEAD") or UNKNOWN_SHA
        dirty = _git("status", "--porcelain") is not None
        return format_stamp(read_version(), sha, dirty)
    supplied = os.environ.get("APP_BUILD_SHA", "").strip()
    return format_stamp(read_version(), supplied or UNKNOWN_SHA)
