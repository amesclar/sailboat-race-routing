"""The repository's test data, in one place, and the command that loads it (SCRUM-1073).

Every file a manual round or an automated test needs is listed in `fixtures/data/manifest.json` with
what it is, the ticket it serves and a line saying what a tester sees if it is right. This script is
the only reader: it checks the manifest against the tree, prints a set's files, and loads a set into
a running stack.

    python scripts/testdata.py check          # a listed file is missing, or a data file is unlisted
    python scripts/testdata.py list           # every set: id, kind and ticket
    python scripts/testdata.py paths <id>     # the files a set is made of
    python scripts/testdata.py load <id>      # load it, or stop if it is already there

`load` is the one that matters to a tester: run it twice and the second run stops with a reason
instead of posting a second copy. A course is not loaded by this script at all: the page parses a
GPX in the browser and the file never leaves it, so `load` prints the path to choose.
"""

from __future__ import annotations

import json
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "fixtures" / "data"
MANIFEST = DATA / "manifest.json"
API = "http://127.0.0.1:8000"
KINDS = ("conditions", "course", "plan", "boat", "document")
USAGE = "usage: python scripts/testdata.py check | list | paths <id> | load <id>"

Opener = Callable[..., Any]


class Set:
    """One entry of the manifest: an id, a kind, its files and the ticket it serves."""

    def __init__(self, raw: dict[str, Any]) -> None:
        self.raw = raw
        self.id = str(raw.get("id", ""))
        self.kind = str(raw.get("kind", ""))
        self.files = [ROOT / str(name) for name in raw.get("files", [])]
        self.tickets = [str(ticket) for ticket in raw.get("tickets", [])]
        self.proves = str(raw.get("proves", ""))

    def __str__(self) -> str:
        ticket = ", ".join(self.tickets) or "no ticket"
        return f"{self.id:34} {self.kind:11} {ticket}"


def _show(path: Path) -> str:
    """A path as a person reads it: from the repository root when it is inside it."""
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def sets() -> list[Set]:
    """Every set the manifest names, in the order it names them."""
    raw = json.loads(MANIFEST.read_text(encoding="utf-8"))
    return [Set(entry) for entry in raw.get("sets", [])]


def find(identifier: str) -> Set:
    """The set with this id, or a stop that says which ids exist."""
    for entry in sets():
        if entry.id == identifier:
            return entry
    known = ", ".join(entry.id for entry in sets()) or "none"
    raise SystemExit(f"no set '{identifier}'; the manifest names: {known}")


def check() -> list[str]:
    """Every way the manifest and the tree disagree, as sentences a person can act on."""
    problems: list[str] = []
    seen: set[str] = set()
    listed: set[Path] = set()
    for entry in sets():
        if not entry.id:
            problems.append("a set has no id")
        if entry.id in seen:
            problems.append(f"{entry.id}: two sets share this id")
        seen.add(entry.id)
        if entry.kind not in KINDS:
            problems.append(f"{entry.id}: unknown kind '{entry.kind}', one of {', '.join(KINDS)}")
        if not entry.tickets:
            problems.append(f"{entry.id}: names no ticket")
        if not entry.proves:
            problems.append(f"{entry.id}: does not say what it proves")
        if not entry.files:
            problems.append(f"{entry.id}: names no file")
        for path in entry.files:
            listed.add(path.resolve())
            if not path.exists():
                problems.append(f"{entry.id}: missing {_show(path)}")
        chart = entry.raw.get("depth_chart")
        if chart and not (ROOT / str(chart)).exists():
            problems.append(f"{entry.id}: missing depth chart {chart}")
    for path in sorted(DATA.rglob("*")):
        if path.is_dir() or path.name in ("README.md", "manifest.json"):
            continue
        if path.resolve() not in listed:
            problems.append(f"{_show(path)} is in the tree and not in the manifest")
    return problems


def _call(method: str, url: str, body: dict[str, Any] | None, opener: Opener) -> tuple[int, Any]:
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(url, data=data, method=method)
    request.add_header("Accept", "application/json")
    if data is not None:
        request.add_header("Content-Type", "application/json")
    try:
        with opener(request) as answer:
            raw = answer.read()
            return answer.status, (json.loads(raw) if raw else None)
    except urllib.error.HTTPError as refused:
        return refused.code, refused.read().decode(errors="replace")


def load(entry: Set, base: str = API, opener: Opener = urllib.request.urlopen) -> str:
    """Load one set into a running stack and say what happened.

    A plan is posted to the leg it names and a set already present stops the run: the point is that
    a second `load` cannot overwrite what a tester was reading. Every other kind says where its
    files go, because no route takes them.
    """
    if entry.kind == "plan":
        leg_id = entry.raw.get("leg_id")
        name = entry.raw.get("name")
        request = entry.raw.get("request")
        if not leg_id or not name or not request:
            raise SystemExit(f"{entry.id}: a plan needs leg_id, name and request")
        status, saved = _call("GET", f"{base}/v1/legs/{leg_id}/plans/saved", None, opener)
        if status != 200:
            raise SystemExit(f"{entry.id}: the API answered {status} for the saved plans of leg {leg_id}")
        if any(plan.get("name") == name for plan in saved or []):
            raise SystemExit(
                f"{entry.id}: already loaded on leg {leg_id} as '{name}'; "
                "delete that saved plan first if you want it again"
            )
        status, body = _call(
            "POST", f"{base}/v1/legs/{leg_id}/plans/saved", {"name": name, "request": request}, opener
        )
        if status != 201:
            raise SystemExit(f"{entry.id}: the API refused the plan with {status}: {body}")
        return f"{entry.id}: saved plan '{name}' on leg {leg_id} (id {(body or {}).get('id')})"
    if entry.kind == "course":
        return (
            f"{entry.id}: open the run page, press 'Import a GPX course', and choose "
            f"{_show(entry.files[0])}"
        )
    if entry.kind == "conditions":
        command = entry.raw.get("load") or "CONDITIONS_RECORDINGS=fixtures/weather ./dev up"
        return f"{entry.id}: already served; start the stack with {command}"
    return f"{entry.id}: {entry.kind} needs no load; its files are in {_show(entry.files[0].parent)}"


def main(argv: list[str]) -> int:
    command = argv[1] if len(argv) > 1 else ""
    if command == "check":
        problems = check()
        for problem in problems:
            print(problem)
        return 1 if problems else 0
    if command == "list":
        for entry in sets():
            print(entry)
        return 0
    if command in ("paths", "load") and len(argv) > 2:
        entry = find(argv[2])
        if command == "paths":
            for path in entry.files:
                print(path.relative_to(ROOT))
            return 0
        print(load(entry))
        return 0
    print(USAGE, file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
