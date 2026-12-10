"""The build stamp: the product version plus the commit the build came from.

One stamp for the whole stack. `VERSION` is the source of truth; the short commit makes every build
distinguishable, and `-dirty` marks a tree whose tracked files were edited after that commit. The
web build computes the same string in `apps/web/vite.config.ts`, and `tests/test_version.py` keeps
the two manifests in step.

A repository beside the process is read whenever the stamp is asked for, so a dev server that
outlives a merge names the code it is serving instead of the code it started on. An image has no
repository and carries the stamp its build was given in `APP_VERSION` and `APP_BUILD_SHA`, so a
change beside it needs a rebuild.

A linked `git worktree add` checkout counts as a repository. There `.git` is a small file holding
`gitdir: <path>` rather than a directory, and the stamp follows that line (SCRUM-733).
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

UNKNOWN_SHA = "unknown"
DEFAULT_VERSION = "0.0.0"
_GIT_DIR = ".git"
# A linked worktree writes `.git` as a file whose first line names the directory that holds HEAD.
_GIT_FILE_PREFIX = "gitdir: "
_REF_PREFIX = "ref: "
# The short form git prints, and the length the stamp carries in the page and on /health.
_SHORT_SHA = 7
# The module's own directories, from app/ up to the root of the image or the repository.
_PARENTS = Path(__file__).resolve().parents


def repo_root(start: Path | None = None) -> Path | None:
    """Return the repository this module sits inside, or None in an image.

    The image copies only `app/`, so the walk finds no `.git`. A container that has the checkout
    mounted elsewhere names it in `APP_REPO_ROOT` (`compose.yaml`), and the walk finds it when the
    repository is mounted beside the image.
    """
    configured = os.environ.get("APP_REPO_ROOT", "").strip()
    if configured and (Path(configured) / _GIT_DIR).exists():
        return Path(configured)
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
    """Return `<version>-<short sha>`, `-dirty` when tracked files changed after the commit."""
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


def build_sha() -> str:
    """Return the short commit this code came from: git, the ref files, then the build's own sha.

    The second try matters in a container: the development overlay mounts `.git` read-only and
    carries no git CLI, so asking the binary alone answered `unknown` for a repository that was
    right there (SCRUM-713). A mounted worktree goes one step further: its `.git` file names a
    gitdir on the host, which is not in the container, so the build's `APP_BUILD_SHA` answers
    instead of `unknown` (SCRUM-733). An image has no repository at all and names its commit the
    same way.
    """
    supplied = os.environ.get("APP_BUILD_SHA", "").strip()
    root = repo_root()
    if root is not None:
        return (
            _git("rev-parse", "--short", "HEAD")
            or _sha_from_git_files(root)
            or supplied
            or UNKNOWN_SHA
        )
    return supplied or UNKNOWN_SHA


def _short(sha: str | None) -> str | None:
    """Trim a commit to the short form the stamp carries; None when there is nothing to trim."""
    trimmed = (sha or "").strip()[:_SHORT_SHA]
    return trimmed or None


def _git_dir(root: Path) -> Path | None:
    """Return the directory that holds HEAD, or None when `.git` names nothing readable.

    A linked worktree's `.git` is a small file, not a directory. One hop is enough: the line names
    the gitdir, and a target that is missing or is itself a file names nothing rather than
    guessing (SCRUM-733).
    """
    git = root / _GIT_DIR
    if git.is_dir():
        return git
    try:
        line = git.read_text(encoding="utf-8").splitlines()[0].strip()
    except (OSError, IndexError):
        return None
    if not line.startswith(_GIT_FILE_PREFIX):
        return None
    named = Path(line[len(_GIT_FILE_PREFIX) :].strip())
    target = named if named.is_absolute() else root / named
    return target if target.is_dir() else None


def _sha_from_git_files(root: Path) -> str | None:
    """Return the commit `.git` names, without running git.

    A checkout writes `ref: refs/heads/<branch>` in `.git/HEAD` and the sha in the file that ref
    names; `git gc` may move the ref into `.git/packed-refs` instead, and a detached HEAD holds the
    sha itself. A linked worktree's `.git` is a file, so the directory is resolved first.
    """
    git_dir = _git_dir(root)
    if git_dir is None:
        return None
    try:
        head = (git_dir / "HEAD").read_text(encoding="utf-8").strip()
    except OSError:
        return None
    if not head.startswith(_REF_PREFIX):
        return _short(head)
    ref = head[len(_REF_PREFIX) :].strip()
    try:
        loose = (git_dir / ref).read_text(encoding="utf-8")
    except OSError:
        try:
            packed = (git_dir / "packed-refs").read_text(encoding="utf-8")
        except OSError:
            return None
        for line in packed.splitlines():
            if line.endswith(f" {ref}"):
                return _short(line.split(" ", 1)[0])
        return None
    return _short(loose)


def build_stamp() -> str:
    """Return the stamp for the code this process is serving now.

    A repository is asked for its commit on every call, so a reload or a page refresh after a pull
    names the new code. An image has no repository: `APP_BUILD_SHA` names the commit its build was
    given, and a change to the code beside it needs a rebuild, which is what a release does.
    """
    root = repo_root()
    if root is not None:
        # `-dirty` needs git itself: a tree's cleanliness is not in the ref files. Untracked
        # paths are left out, so a scratch folder (`artifacts/`) does not mark a build that
        # matches its commit as edited (SCRUM-714).
        dirty = _git("status", "--porcelain", "--untracked-files=no") is not None
        return format_stamp(read_version(), build_sha(), dirty)
    return format_stamp(read_version(), build_sha())
