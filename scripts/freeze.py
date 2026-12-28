"""The manual-round freeze on the round's testing branch (SCRUM-1058, SCRUM-1413).

A manual round tests a `testing/<version>` branch cut from the frozen `develop` commit (owner
decision, 2026-12-27, SCRUM-1413). `develop` stays open for code; only the testing branch is
frozen. `docs/freeze.json` is the freeze record: the open round, its `VERSION`, its commit, its
testing branch, the date it opened and whether the round has closed before the cut, or
`"round": null` when no round is open. The `rules check` job runs

    python scripts/freeze.py check --base <pull request base sha> --base-branch <base branch>

on every pull request. The guard applies only when the pull request base is the testing branch
named in the record; a pull request into `develop` is not blocked. A coding change on the testing
branch needs the label `freeze-exception` (read through `FREEZE_EXCEPTION`). Locally:

    python scripts/freeze.py status
    python scripts/freeze.py check --files <path>... [--base-branch <branch>]
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FREEZE = ROOT / "docs" / "freeze.json"
USAGE = (
    "usage: python scripts/freeze.py [status | check (--base <ref> | --files <path>...) "
    "[--base-branch <branch>] [--exception]]"
)
# Paths whose change cannot change what the stack builds or serves.
NON_CODING_PREFIXES = (
    "docs/",
    ".rules/",
    "scripts/",
    "fixtures/",
    "apps/api/tests/",
    "apps/web/src/fixtures/",
    ".github/",
    ".kiro/",
    ".freebuff/",
)
# The root `dev` helper is a developer command: it changes no build and no served code (SCRUM-1348).
NON_CODING_FILES = {"tools.lock", "rules.json", "dev"}
WEB_TEST = re.compile(r"\.test\.tsx?$")


class Unreadable(SystemExit):
    """The freeze record cannot be read, as a stop that says which file and why."""


def load(path: Path | None = None) -> dict:
    """Return the freeze record, or an empty record when the file is not there."""
    path = FREEZE if path is None else path
    if not path.is_file():
        return {}
    try:
        found = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as error:
        raise Unreadable(f"{path}: not valid JSON: {error}") from error
    return found if isinstance(found, dict) else {}


def is_coding(path: str) -> bool:
    """True when a changed path can alter what the stack builds or serves."""
    if path in NON_CODING_FILES or path.startswith(NON_CODING_PREFIXES):
        return False
    if "/" not in path and path.endswith(".md"):
        return False
    if path.startswith("apps/web/src/") and WEB_TEST.search(path):
        return False
    return True


def build(record: dict) -> str:
    """The round's build as the page and /health report it."""
    return f"{record.get('version', '?')}-{record.get('commit', '?')}"


def frozen_branch(record: dict) -> str:
    """The testing branch an open round freezes, or a stop that names the missing field."""
    branch = record.get("branch")
    if record.get("round") and not branch:
        raise Unreadable(
            "docs/freeze.json: the open round has no branch; add the testing branch "
            "(for example testing/0.2.7)"
        )
    return str(branch or "")


def status(record: dict) -> str:
    """One line for a person: the frozen testing branch and build, or that no round is open."""
    if not record.get("round"):
        return "no manual round is open; develop is not frozen"
    branch = frozen_branch(record)
    opened = f", opened {record['opened']}" if record.get("opened") else ""
    where = f"testing branch {branch} at {build(record)}"
    if record.get("round_closed"):
        return (
            f"round closed, freeze until cut: {where} by manual round {record['round']}{opened}; "
            "develop is open for code"
        )
    return (
        f"{where} is frozen by manual round {record['round']}{opened}; "
        "develop is open for code"
    )


def problems(files: list[str], record: dict, base_branch: str | None = None) -> list[str]:
    """Every coding path that waits while the record names an open round and frozen branch."""
    if not record.get("round"):
        return []
    branch = frozen_branch(record)
    if base_branch is not None and base_branch != branch:
        return []
    waiting = sorted({path for path in files if is_coding(path)})
    if not waiting:
        return []
    said = [
        f"testing branch {branch} is frozen by manual round {record['round']} at {build(record)}: "
        f"only documentation and non-coding changes merge into {branch} during a round "
        "(SCRUM-1058, SCRUM-1413)."
    ]
    said.extend(f"coding change that waits: {path}" for path in waiting)
    said.append(
        "If the owner agreed this blocker code fix in chat, the pull request carries the label "
        "'freeze-exception'."
    )
    return said


def git_files(base: str) -> list[str]:
    """The files a pull request changes from its base to HEAD."""
    done = subprocess.run(
        ["git", "diff", "--name-only", "--diff-filter=ACMRT", f"{base}...HEAD"],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    if done.returncode != 0:
        raise SystemExit(f"git diff {base}...HEAD failed: {done.stderr.strip()}")
    return [line.strip() for line in done.stdout.splitlines() if line.strip()]


def _exception_flag() -> bool:
    value = os.environ.get("FREEZE_EXCEPTION", "")
    return value not in ("", "0", "false", "False")


def _base_branch_flag() -> str | None:
    value = os.environ.get("FREEZE_BASE_BRANCH", "").strip()
    return value or None


def main(argv: list[str] | None = None) -> int:
    """Print the freeze status or check a change, and return the exit status."""
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] == "status":
        print(status(load()))
        return 0
    if args[0] != "check":
        print(USAGE, file=sys.stderr)
        return 2
    exception = False
    base: str | None = None
    base_branch = _base_branch_flag()
    files: list[str] = []
    saw_files = False
    rest = args[1:]
    index = 0
    while index < len(rest):
        word = rest[index]
        if word == "--exception":
            exception = True
            index += 1
        elif word == "--base" and index + 1 < len(rest):
            base = rest[index + 1]
            index += 2
        elif word == "--base-branch" and index + 1 < len(rest):
            base_branch = rest[index + 1]
            index += 2
        elif word == "--files":
            saw_files = True
            files = []
            index += 1
        elif saw_files and not word.startswith("--"):
            files.append(word)
            index += 1
        else:
            print(USAGE, file=sys.stderr)
            return 2
    if base is None and not saw_files:
        print(USAGE, file=sys.stderr)
        return 2
    record = load()
    if not record.get("round"):
        print("no manual round is open; develop is not frozen")
        return 0
    branch = frozen_branch(record)
    if base_branch is not None and base_branch != branch:
        print(
            f"freeze check OK: base {base_branch} is not the frozen testing branch {branch}; "
            "develop is open for code"
        )
        return 0
    if exception or _exception_flag():
        print(f"freeze exception: manual round {record['round']} allows this change (SCRUM-1058)")
        return 0
    changed = files if saw_files else git_files(base or "")
    found = problems(changed, record, base_branch)
    if found:
        print("\n".join(found), file=sys.stderr)
        return 1
    print(
        f"freeze check OK: changes are documentation or non-coding "
        f"(manual round {record['round']}, testing branch {branch})"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
