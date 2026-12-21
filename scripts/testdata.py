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
instead of posting a second copy. A plan set is a file under `fixtures/data/plans`; loading one makes
the event, the course, the boat reference and the saved plan it needs, using names rather than ids, so
it works on any store (SCRUM-1075). A course is not loaded by this script at all: the page parses a
GPX in the browser and the file never leaves it, so `load` prints the full path to choose.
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
        # The words a tester reads to find the set: the row a course makes, the plan's own name, or
        # the file a boat set brings (SCRUM-1087). The set id is a handle, so the label says where.
        self.label = str(raw.get("label", ""))
        self.files = [ROOT / str(name) for name in raw.get("files", [])]
        self.tickets = [str(ticket) for ticket in raw.get("tickets", [])]
        self.proves = str(raw.get("proves", ""))

    def __str__(self) -> str:
        ticket = ", ".join(self.tickets) or "no ticket"
        line = f"{self.id:34} {self.kind:11} {ticket}"
        return f"{line}\n{'':46}look for: {self.label}" if self.label else line


def _show(path: Path) -> str:
    """A path as a person reads it: the full absolute path, wherever the command runs."""
    return str(path.resolve())


def _imported(quote: str) -> str:
    """A file's provenance in the page's own words: `Imported from <file name>`.

    The page stores that line when a tester imports a GPX (SCRUM-766), and a plan's file names the
    course by its repository path. One shape for both, so one set reads one way (SCRUM-1087).
    """
    if not quote or quote.startswith("Imported from "):
        return quote
    return f"Imported from {Path(quote).name}"


def _plan_name(entry: Set) -> str | None:
    """The name the set's plan file loads, or None when the file cannot say."""
    path = ROOT / str(entry.raw.get("file", ""))
    if not path.is_file():
        return None
    try:
        return str(json.loads(path.read_text(encoding="utf-8"))["name"])
    except (KeyError, ValueError):
        return None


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
        if entry.kind == "plan" and not entry.raw.get("file"):
            problems.append(f"{entry.id}: a plan names the file it loads through 'file'")
        if not entry.label:
            problems.append(f"{entry.id}: has no label; a tester needs the words the app shows for it")
        if entry.kind == "course" and entry.files:
            course = entry.files[0]
            if entry.id != course.stem:
                problems.append(
                    f"{entry.id}: a course set id is its GPX file stem '{course.stem}'"
                )
            shown = f"Imported from {course.name}"
            if entry.label != shown:
                problems.append(
                    f"{entry.id}: the label '{entry.label}' is not '{shown}'"
                )
        if entry.kind == "plan" and entry.raw.get("file") and (ROOT / str(entry.raw["file"])).is_file():
            name = _plan_name(entry)
            if name is None:
                problems.append(f"{entry.id}: its plan file names no plan")
            else:
                if not name.startswith(entry.id):
                    problems.append(
                        f"{entry.id}: the plan is named '{name}', which does not start with the set id"
                    )
                if entry.label != name:
                    problems.append(
                        f"{entry.id}: the label '{entry.label}' is not the plan's name '{name}'"
                    )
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


class Api:
    """The routes a load uses, with every refusal turned into a stop that says what happened."""

    def __init__(self, base: str = API, opener: Opener = urllib.request.urlopen) -> None:
        self.base = base.rstrip("/")
        self.opener = opener

    def _call(self, method: str, path: str, body: dict[str, Any] | None = None) -> Any:
        data = None if body is None else json.dumps(body).encode()
        request = urllib.request.Request(f"{self.base}{path}", data=data, method=method)
        request.add_header("Accept", "application/json")
        if data is not None:
            request.add_header("Content-Type", "application/json")
        try:
            with self.opener(request) as answer:
                raw = answer.read()
        except urllib.error.HTTPError as refused:
            said = refused.read().decode(errors="replace")
            raise SystemExit(f"{method} {path}: the API answered {refused.code}: {said}") from refused
        except urllib.error.URLError as away:
            raise SystemExit(
                f"{method} {path}: no API at {self.base}. Start the stack with ./dev up ({away.reason})"
            ) from away
        return json.loads(raw) if raw else None

    def get(self, path: str) -> Any:
        return self._call("GET", path)

    def post(self, path: str, body: dict[str, Any]) -> Any:
        return self._call("POST", path, body)


def _leg(api: Api, event: dict[str, Any]) -> tuple[int, str]:
    """The leg to save on, and the event it belongs to.

    The page opens the first leg of the first event, so a plan has to be on that leg to appear under
    Saved plans; a plan on any other leg looks like a plan that failed to load (SCRUM-1075). The
    store's own event is used even when the set names another one, and only an empty store gets the
    set's event made for it.
    """
    races = api.get("/v1/events")
    if races and races[0].get("legs"):
        return int(races[0]["legs"][0]["id"]), str(races[0].get("name"))
    made = api.post("/v1/events", event)
    return int(made["legs"][0]["id"]), str(event.get("name"))


def _saved(api: Api) -> list[tuple[int, str]]:
    """Every saved plan on every leg the store holds, as (leg id, name)."""
    found: list[tuple[int, str]] = []
    for race in api.get("/v1/events"):
        for leg in race.get("legs", []):
            for stored in api.get(f"/v1/legs/{leg['id']}/plans/saved"):
                found.append((int(leg["id"]), str(stored.get("name"))))
    return found


def _boat(api: Api, hull: str) -> dict[str, Any]:
    """The store's boat of this hull; the seed makes one of every class it holds."""
    for boat in api.get("/v1/boats"):
        if boat.get("type") == hull:
            return boat
    raise SystemExit(f"no boat of type {hull} on the stack; a store seeds one per class it holds")


def _polar(api: Api, boat_id: int) -> dict[str, Any]:
    """The table the boat reads, which belongs to its hull."""
    found = api.get(f"/v1/boats/{boat_id}/polar-sets")
    if not found:
        raise SystemExit(f"the boat {boat_id} reads no polar table; a plan needs one")
    return found[0]


def _course(api: Api, leg_id: int, course: dict[str, Any]) -> dict[str, Any]:
    """The leg's course with these marks, made if it is not there; the marks decide, not the id."""
    names = [mark["name"] for mark in course["marks"]]
    for stored in api.get(f"/v1/legs/{leg_id}/courses"):
        if [mark["name"] for mark in stored["marks"]] == names:
            return stored
    return api.post(f"/v1/legs/{leg_id}/courses", course)


def load_plan(entry: Set, api: Api) -> str:
    """Make the event, the course and the saved plan a plan set needs, in that order.

    The set names a hull, an event and a course; the ids come from the store, so nothing is pinned to
    one database. A plan already saved under the set's name stops the run before anything is made, so
    a second `load` cannot overwrite what a tester was reading.
    """
    path = ROOT / str(entry.raw.get("file", ""))
    if not path.exists():
        raise SystemExit(f"{entry.id}: missing {_show(path)}")
    plan = json.loads(path.read_text(encoding="utf-8"))
    name = plan["name"]
    leg_id, event_name = _leg(api, plan["event"])
    for leg, saved in _saved(api):
        if leg == leg_id and saved == name:
            raise SystemExit(
                f"{entry.id}: already loaded on leg {leg_id} as '{name}'; "
                "delete that saved plan first if you want it again"
            )
    boat = _boat(api, plan["boat"]["type"])
    polar = _polar(api, boat["id"])
    # The row a tester looks for is the page's own line, not a repository path: the loader writes the
    # same words the page writes when a GPX is imported (SCRUM-1087).
    made = dict(plan["course"], source_quote=_imported(str(plan["course"].get("source_quote") or "")) or None)
    course = _course(api, leg_id, made)
    request = dict(
        plan["request"], course_id=course["id"], boat_id=boat["id"], polar_set_id=polar["id"]
    )
    saved = api.post(f"/v1/legs/{leg_id}/plans/saved", {"name": name, "request": request})
    legs = len((saved or {}).get("plan", {}).get("legs", []))
    return (
        f"{entry.id}: saved plan '{name}' on leg {leg_id} of '{event_name}' "
        f"(id {(saved or {}).get('id')}), {legs} legs; open it from Saved plans on the run page"
    )


def load(entry: Set, base: str = API, opener: Opener = urllib.request.urlopen) -> str:
    """Load one set into a running stack and say what happened.

    A plan is made from its file and stops when it is already there. Every other kind says where its
    files go, because no route takes them.
    """
    if entry.kind == "plan":
        return load_plan(entry, Api(base, opener))
    if entry.kind == "course":
        row = f"; the row then reads '{entry.label}'" if entry.label else ""
        return (
            f"{entry.id}: open the run page, press 'Import a GPX course', and choose "
            f"{_show(entry.files[0])}{row}"
        )
    if entry.kind == "conditions":
        command = entry.raw.get("load") or "CONDITIONS_RECORDINGS=fixtures/weather ./dev up"
        return f"{entry.id}: already served; start the stack with {command}"
    if entry.raw.get("load"):
        said = str(entry.raw["load"])
        for name in entry.raw.get("files", []):
            name = str(name)
            said = said.replace(name, _show(ROOT / name))
        return f"{entry.id}: {said}"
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
                print(_show(path))
            return 0
        print(load(entry))
        return 0
    print(USAGE, file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
