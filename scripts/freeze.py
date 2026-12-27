"""The manual-round freeze on develop (SCRUM-1058).

While a manual test round is open, develop takes documentation and non-coding changes only: docs,
rules, manual checks, tests, test data, scripts and CI. A change that can alter what the stack
builds or serves waits on its branch until the cut (owner decision, 2026-12-27, SCRUM-1404). One
exception: a change the owner asks for by name, whose pull request carries the label
`freeze-exception`.

`docs/freeze.json` is the freeze record: the open round, its `VERSION`, its commit and the date it
opened, or `"round": null` when no round is open. The `rules check` job runs

    python scripts/freeze.py check --base <pull request base sha>

and reads whether the pull request carries the label through `FREEZE_EXCEPTION`. Locally:

    python scripts/freeze.py status
    python scripts/freeze.py check --files <path>...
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
USAGE = "usage: python scripts/freeze.py [status | check (--base <ref> | --files <path>...) [--exception]]"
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


def status(record: dict) -> str:
    """One line for a person: the open round and its build, or that develop is not frozen."""
    if not record.get("round"):
        return "no manual round is open; develop is not frozen"
    opened = f", opened {record['opened']}" if record.get("opened") else ""
    return (
        f"develop is frozen by manual round {record['round']} at {build(record)}{opened}; "
        "documentation and non-coding changes merge, coding changes wait"
    )


def problems(files: list[str], record: dict) -> list[str]:
    """Every coding path that waits while the record names an open round."""
    if not record.get("round"):
        return []
    waiting = sorted({path for path in files if is_coding(path)})
    if not waiting:
        return []
    said = [
        f"develop is frozen by manual round {record['round']} at {build(record)}: "
        "only documentation and non-coding changes merge during a round (SCRUM-1058)."
    ]
    said.extend(f"coding change that waits: {path}" for path in waiting)
    said.append(
        "If the owner asked for this change, the pull request carries the label 'freeze-exception'."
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
    if exception or _exception_flag():
        print(f"freeze exception: manual round {record['round']} allows this change (SCRUM-1058)")
        return 0
    changed = files if saw_files else git_files(base or "")
    found = problems(changed, record)
    if found:
        print("\n".join(found), file=sys.stderr)
        return 1
    print(
        f"freeze check OK: changes are documentation or non-coding (manual round {record['round']})"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
