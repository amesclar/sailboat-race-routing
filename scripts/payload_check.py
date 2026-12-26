"""Check a saved Network response or request body against the step's fixed values (SCRUM-1385).

Some manual steps ask the tester to read a JSON response in the browser's Network tab and compare
its values with fixed words, such as the model name on the conditions line (SCRUM-1106). This
script does the reading: save the JSON to a file, then run the case the step names:

    python scripts/payload_check.py SCRUM-1106.1 conditions.json
    ./dev check SCRUM-1106.1 conditions.json

The case name is the key test ticket and the step number, the same words the step prints. In the
Network tab, right-click the request, pick Copy, then Copy response; for a request body copied
from the Payload tab, pick Copy request. `-` reads the paste from standard input.

Each case prints one line per value: `PASS` when it matches, `FAIL` when it does not, with the value
it found. The exit status is 0 when every line passes, 1 when one fails, and 2 on a bad call or a
file that is not JSON. A cross-check case takes more than one file, named in the order the step
gives them (SCRUM-1211.2 takes the import response, the polar sets list and the plan request).
"""

from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

USAGE = "usage: python scripts/payload_check.py <case> <file>..."
CONDITIONS_SOURCE = "NOAA HRRR (3 km) via Open-Meteo"
CHECK = tuple[bool, str]
Case = Callable[[list[Any]], list[CHECK]]


class Refused(Exception):
    """A stop with a sentence for the tester: a file of the wrong shape for the case."""


def same(label: str, expected: Any, found: Any) -> CHECK:
    """Return a pass when the value matches, or a fail that names what it found."""
    if found == expected:
        return (True, f"{label} is `{expected}`")
    return (False, f"{label}: expected `{expected}`, found `{found}`")


def number(label: str, found: Any) -> CHECK:
    """Return a pass when the value is a number (not a truth value or text)."""
    ok = isinstance(found, (int, float)) and not isinstance(found, bool)
    if ok:
        return (True, f"{label} is a number (`{found}`)")
    return (False, f"{label} is a number, found `{found}`")


def _document(docs: list[Any]) -> dict[str, Any]:
    """Return the first file as a JSON object, or refuse a file of another shape."""
    if not isinstance(docs[0], dict):
        raise Refused("the first file is not a JSON object")
    return docs[0]


def _plan_legs(docs: list[Any]) -> list[dict[str, Any]]:
    """Return the plan's legs list, or refuse a file that is not a plan response."""
    document = _document(docs)
    legs = document.get("legs")
    if not isinstance(legs, list) or not legs:
        raise Refused("the file is not a plan response: it carries no `legs` list")
    return [leg if isinstance(leg, dict) else {} for leg in legs]


def _time(text: Any) -> datetime | None:
    """Return an ISO time from the JSON, or None when the value is not a time."""
    if not isinstance(text, str) or not text:
        return None
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None


def check_conditions(docs: list[Any]) -> list[CHECK]:
    """SCRUM-1106.1: the /api/v1/conditions response names its model, mode, resolution and time."""
    document = _document(docs)
    wind = document.get("wind")
    wind = wind if isinstance(wind, dict) else {}
    retrieved = wind.get("retrieved_at")
    return [
        same("wind.source", CONDITIONS_SOURCE, wind.get("source")),
        same("wind.mode", "archived", wind.get("mode")),
        same("wind.resolution_km", 3, wind.get("resolution_km")),
        (
            isinstance(retrieved, str) and retrieved != "",
            f"wind.retrieved_at is a time (found `{retrieved}`)"
            if isinstance(retrieved, str) and retrieved != ""
            else f"wind.retrieved_at is a time, found `{retrieved}`",
        ),
    ]


def check_wind_ends(docs: list[Any]) -> list[CHECK]:
    """SCRUM-1103.2: each leg carries both ends, and a leg over two hours differs at them."""
    legs = _plan_legs(docs)
    fields = ("tws_knots", "wind_from_deg", "end_tws_knots", "end_wind_from_deg")
    missing: list[str] = []
    for position, leg in enumerate(legs, start=1):
        absent = [
            name
            for name in fields
            if not isinstance(leg.get(name), (int, float)) or isinstance(leg.get(name), bool)
        ]
        if absent:
            missing.append(f"leg {position}: {', '.join(absent)}")
    if missing:
        have = (False, "every leg has a number for the four wind fields; missing on " + "; ".join(missing))
    else:
        have = (True, f"every leg has a number for {', '.join(fields)}")
    long_legs: list[tuple[int, dict[str, Any]]] = []
    for position, leg in enumerate(legs, start=1):
        started, arrived = _time(leg.get("started_at")), _time(leg.get("arrived_at"))
        if started is not None and arrived is not None and (arrived - started).total_seconds() > 7200:
            long_legs.append((position, leg))
    if not long_legs:
        differs: CHECK = (True, "no leg is longer than two hours, so no twin ends to compare")
    else:
        same_ends = [
            str(position)
            for position, leg in long_legs
            if leg.get("tws_knots") == leg.get("end_tws_knots")
            and leg.get("wind_from_deg") == leg.get("end_wind_from_deg")
        ]
        if same_ends:
            differs = (
                False,
                "every leg over two hours differs at its twin ends; leg "
                + ", ".join(same_ends)
                + " reads the same at both ends",
            )
        else:
            differs = (
                True,
                f"every leg over two hours differs at its twin ends ({len(long_legs)} checked)",
            )
    return [have, differs]


def check_sail_changes(docs: list[Any]) -> list[CHECK]:
    """SCRUM-1104.2: each sail change has a sail and a point, and sits inside its leg."""
    legs = _plan_legs(docs)
    out: list[CHECK] = []
    bad_list = [str(position) for position, leg in enumerate(legs, start=1) if not isinstance(leg.get("sail_changes"), list)]
    out.append(
        (
            not bad_list,
            "every leg carries a `sail_changes` list"
            if not bad_list
            else "every leg carries a `sail_changes` list; missing on leg " + ", ".join(bad_list),
        )
    )
    changes = [
        (position, leg, change)
        for position, leg in enumerate(legs, start=1)
        if isinstance(leg.get("sail_changes"), list)
        for change in leg["sail_changes"]
    ]
    count = sum(len(leg.get("sail_changes") or []) for leg in legs if isinstance(leg.get("sail_changes"), list))
    out.append(
        (
            count > 0,
            f"the plan carries at least one sail change ({count} found)",
        )
    )
    if not changes:
        return out
    bad_shape: list[str] = []
    outside: list[str] = []
    for position, leg, change in changes:
        raw = change if isinstance(change, dict) else {}
        sail = raw.get("sail")
        distance = raw.get("distance_nm")
        from_seconds = raw.get("from_seconds")
        latitude, longitude = raw.get("latitude"), raw.get("longitude")
        if not (
            isinstance(sail, str)
            and sail != ""
            and isinstance(latitude, (int, float))
            and isinstance(longitude, (int, float))
            and isinstance(distance, (int, float))
            and isinstance(from_seconds, (int, float))
        ):
            bad_shape.append(f"leg {position}")
            continue
        leg_distance = leg.get("distance_nm")
        started, arrived = _time(leg.get("started_at")), _time(leg.get("arrived_at"))
        duration = (arrived - started).total_seconds() if started and arrived else None
        if (
            isinstance(leg_distance, (int, float))
            and not 0 < distance < leg_distance
        ) or (duration is not None and not 0 <= from_seconds <= duration):
            outside.append(f"leg {position} at {distance} nm")
    out.append(
        (
            not bad_shape,
            "every sail change has a sail, a position, a distance and a time"
            if not bad_shape
            else "every sail change has a sail, a position, a distance and a time; short on "
            + ", ".join(bad_shape),
        )
    )
    out.append(
        (
            not outside,
            f"every sail change sits inside its leg ({len(changes)} checked)"
            if not outside
            else "every sail change sits inside its leg; outside on " + ", ".join(outside),
        )
    )
    return out


def check_validation(min_positions: int) -> Case:
    """Return a case for the /api/v1/legs/<leg>/validation request body."""

    def check(docs: list[Any]) -> list[CHECK]:
        document = _document(docs)
        positions = document.get("positions")
        positions = positions if isinstance(positions, list) else []
        shaped = all(
            isinstance(point, dict)
            and isinstance(point.get("latitude"), (int, float))
            and isinstance(point.get("longitude"), (int, float))
            for point in positions
        )
        return [
            number("course_id", document.get("course_id")),
            (
                shaped,
                f"every position carries a latitude and a longitude ({len(positions)} checked)"
                if shaped
                else "every position carries a latitude and a longitude; one does not",
            ),
            (
                len(positions) >= min_positions,
                f"positions holds at least {min_positions} marks ({len(positions)} found)",
            ),
        ]

    return check


def check_saved_plan(docs: list[Any]) -> list[CHECK]:
    """SCRUM-839.1 and SCRUM-999.1: the saved plan request body names Saturday and its inputs."""
    document = _document(docs)
    request = document.get("request")
    request = request if isinstance(request, dict) else {}
    keys = ("starts_at", "course_id", "boat_id", "polar_set_id")
    missing = [name for name in keys if request.get(name) in (None, "")]
    return [
        same("name", "Saturday", document.get("name")),
        (
            not missing,
            "request holds the plan's inputs (starts_at, course_id, boat_id, polar_set_id)"
            if not missing
            else "request holds the plan's inputs; missing " + ", ".join(missing),
        ),
    ]


def check_polar_id(docs: list[Any]) -> list[CHECK]:
    """SCRUM-1211.2: the new polar-sample id agrees in the import, the list and the plan request."""
    imported = _document(docs[:1])
    polar_id = imported.get("id")
    named = imported.get("name")
    first = (
        isinstance(polar_id, int) and not isinstance(polar_id, bool) and named == "polar-sample",
        f"the import response is the `polar-sample` row (id `{polar_id}`)",
    )
    polar_sets = docs[1] if isinstance(docs[1], list) else []
    listed = any(
        isinstance(row, dict) and row.get("id") == polar_id and row.get("name") == "polar-sample"
        for row in polar_sets
    )
    second = (
        listed,
        f"the boat's polar sets list carries id `{polar_id}` as `polar-sample`",
    )
    request = _document(docs[2:])
    third = same("the plan request's polar_set_id", polar_id, request.get("polar_set_id"))
    return [first, second, third]


CASES: dict[str, tuple[int, Case]] = {
    "SCRUM-659.1": (1, check_validation(6)),
    "SCRUM-839.1": (1, check_saved_plan),
    "SCRUM-999.1": (1, check_saved_plan),
    "SCRUM-1004.1": (1, check_validation(6)),
    "SCRUM-1103.2": (1, check_wind_ends),
    "SCRUM-1104.2": (1, check_sail_changes),
    "SCRUM-1106.1": (1, check_conditions),
    "SCRUM-1211.2": (3, check_polar_id),
}


def read_file(path: str) -> Any:
    """Return the JSON in a file, or the paste on standard input for `-`."""
    if path == "-":
        return json.loads(sys.stdin.read())
    return json.loads(Path(path).read_text(encoding="utf-8"))


def main(argv: list[str] | None = None) -> int:
    """Run one case over the given files, print one line per value, and return the exit status."""
    argv = list(sys.argv[1:] if argv is None else argv)
    known = ", ".join(sorted(CASES))
    if len(argv) < 2:
        print(USAGE, file=sys.stderr)
        print(f"the cases are: {known}", file=sys.stderr)
        return 2
    name, paths = argv[0], argv[1:]
    if name not in CASES:
        print(f"no case named {name}; the cases are: {known}", file=sys.stderr)
        return 2
    wanted, check = CASES[name]
    if len(paths) != wanted:
        print(f"{name} needs {wanted} file(s), {len(paths)} given. {USAGE}", file=sys.stderr)
        return 2
    docs: list[Any] = []
    for path in paths:
        try:
            docs.append(read_file(path))
        except OSError as error:
            print(f"{path}: cannot read: {error}", file=sys.stderr)
            return 2
        except ValueError as error:
            print(f"{path}: not valid JSON: {error}", file=sys.stderr)
            return 2
    try:
        results = check(docs)
    except Refused as error:
        print(f"{name}: {error}", file=sys.stderr)
        return 2
    for ok, saying in results:
        print(("PASS  " if ok else "FAIL  ") + saying)
    return 0 if all(ok for ok, _ in results) else 1


if __name__ == "__main__":
    sys.exit(main())
