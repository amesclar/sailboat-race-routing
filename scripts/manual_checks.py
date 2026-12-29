"""Print a manual check as the checklist a test ticket carries (SCRUM-870).

A manual tester copies a section of `docs/manual-checks.md` into the ticket they test from, then types
a ``✅``, a ``❌`` or a ``⚠️`` after every inspection criterion and deletes the ones that did not happen.
This script does the typing: it prints the section with all three markers already after each
criterion, so the tester only removes the wrong ones, and it opens the print with the start block every plan carries
(SCRUM-899) — the commands to run and the traps to rule out — as written, with no markers.

    python scripts/manual_checks.py --list             # the section headings
    python scripts/manual_checks.py SCRUM-830          # one section, start block first, markers prefilled
    python scripts/manual_checks.py SCRUM-830 SCRUM-738

A section is found by a case-insensitive substring of its `##` heading, and a substring that names
several sections is refused rather than guessed. Markers go at the end of an item, not at the end of
its first physical line: a criterion wrapped over three lines is marked once, after the sentence.
A fenced code block is never marked, an item that ends in ``:`` is a lead-in to nested criteria and
is left alone, and a marker already in the text is not doubled.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "docs" / "manual-checks.md"
MARKER = " ✅ / ❌ / ⚠️"
# A line that carries any result already is done: the tester removes the ones that did not happen (SCRUM-1053).
RESULTS = ("✅", "❌", "⚠️")
PREAMBLE = "Every test plan starts here"
USAGE = "usage: python scripts/manual_checks.py [--list | SECTION ...]"

HEADING = re.compile(r"^## (?P<title>\S.*)$")
ITEM = re.compile(r"^(?P<indent>[ \t]*)(?:[-*] |\d+\. )(?P<text>.*)$")
FENCE = re.compile(r"^[ \t]*(?:```|~~~)")


class Section:
    """One `##` heading of the page and the lines under it."""

    def __init__(self, title: str, body: list[str]) -> None:
        self.title = title
        self.body = body


def sections(text: str) -> list[Section]:
    """Return every `##` section in page order, with the level-1 heading and prose above left out."""
    found: list[Section] = []
    title: str | None = None
    body: list[str] = []
    for line in text.splitlines():
        heading = HEADING.match(line)
        if heading:
            if title is not None:
                found.append(Section(title, body))
            title = heading.group("title").strip()
            body = []
        elif title is not None:
            body.append(line)
    if title is not None:
        found.append(Section(title, body))
    return found


def select(found: list[Section], wanted: list[str]) -> list[Section]:
    """Return the sections each query names, in query order, refusing an unknown or ambiguous one."""
    picked: list[Section] = []
    for query in wanted:
        matches = [section for section in found if query.casefold() in section.title.casefold()]
        if not matches:
            raise LookupError(f"no section matches '{query}'. The sections are:\n{_titles(found)}")
        if len(matches) > 1:
            raise LookupError(
                f"'{query}' names {len(matches)} sections: {', '.join(s.title for s in matches)}. "
                "Use more of the heading."
            )
        if matches[0] not in picked:
            picked.append(matches[0])
    return picked


KEY = re.compile(r"SCRUM-\d+")
GOAL = "**Goal:**"
SYSTEM_SETUP = "**System setup:**"
INITIAL_STATE = "**Initial app state:**"
# Setup and prose, not a check: these carry no System setup and no Initial app state (SCRUM-1090, SCRUM-1192).
NOT_A_CHECK = (
    "Every test plan starts here",
    "How a test section is written",
    "Before you start: which port is which",
    "Am I testing this commit?",
    "Why some of this is not automated",
)
LABEL = re.compile(r"^\*\*System setup:\*\* `(?P<label>[^`]+)`")


def keys(section: Section) -> list[str]:
    """The ticket keys a heading names, so a round can look one up without guessing (SCRUM-1089)."""
    return KEY.findall(section.title)


def doubled(found: list[Section]) -> list[str]:
    """Every key that two headings name, as a sentence a person can act on."""
    named: dict[str, list[str]] = {}
    for section in found:
        for key in keys(section):
            named.setdefault(key, []).append(section.title)
    return [
        f"{key} is named by {len(titles)} headings: {'; '.join(titles)}"
        for key, titles in named.items()
        if len(titles) > 1
    ]


def untitled(wanted: list[str], found: list[Section]) -> list[str]:
    """Every key that no heading names, in the order it was asked for."""
    named = {key for section in found for key in keys(section)}
    return [key for key in wanted if key not in named]


def checks(found: list[Section]) -> list[Section]:
    """The sections a tester runs, with the setup and prose sections left out."""
    return [section for section in found if not section.title.startswith(NOT_A_CHECK)]


def goalless(found: list[Section]) -> list[str]:
    """Every check that leaves out its one Goal line at the top (SCRUM-1164)."""
    said: list[str] = []
    for section in checks(found):
        lines = [line for line in section.body if line.startswith(GOAL)]
        first = next((line for line in section.body if line.strip()), "")
        if not lines:
            said.append(f"{section.title}: no Goal line")
        elif len(lines) > 1:
            said.append(f"{section.title}: {len(lines)} Goal lines")
        elif not lines[0][len(GOAL) :].strip():
            said.append(f"{section.title}: no Goal text")
        elif not first.startswith(GOAL):
            said.append(f"{section.title}: the Goal line is not first")
    return said


def untagged(found: list[Section]) -> list[str]:
    """Every check that leaves out its System setup or its Initial app state line (SCRUM-1090, SCRUM-1192)."""
    said: list[str] = []
    for section in checks(found):
        for prefix, name in ((SYSTEM_SETUP, "System setup"), (INITIAL_STATE, "Initial app state")):
            lines = [line for line in section.body if line.startswith(prefix)]
            if not lines:
                said.append(f"{section.title}: no {name} line")
            elif not any(line[len(prefix) :].strip() for line in lines):
                said.append(f"{section.title}: no {name} text")
    return said


def labels(found: list[Section]) -> list[tuple[str, str]]:
    """Each check's System setup data label, as (heading, the set label it names or '')."""
    found_labels: list[tuple[str, str]] = []
    for section in checks(found):
        label = ""
        for line in section.body:
            matched = LABEL.match(line)
            if matched:
                label = matched.group("label")
                break
        found_labels.append((section.title, label))
    return found_labels


LOAD = re.compile(r"`\./dev data load ([^`;]+)")


def load_ids(section: Section) -> list[str]:
    """Return the set ids a section loads, in order, skipping the placeholder in the rules (SCRUM-1372)."""
    names: list[str] = []
    for line in section.body:
        for match in LOAD.finditer(line):
            name = match.group(1).strip()
            if name and not name.startswith("<") and name not in names:
                names.append(name)
    return names


def missing_loads(found: list[Section], served: list[str]) -> list[str]:
    """Return every set id a check names that the manifest does not serve (SCRUM-1372)."""
    return [
        f"{section.title}: {name} is not a set in the manifest"
        for section in checks(found)
        for name in load_ids(section)
        if name not in served
    ]


def paths(found: list[Section]) -> list[str]:
    """Every System setup line that names a path, with the `./dev` command allowed (SCRUM-1090)."""
    said: list[str] = []
    for section in found:
        for line in section.body:
            if line.startswith(SYSTEM_SETUP):
                for word in line.replace("./dev", "").split():
                    if "/" in word:
                        said.append(f"{section.title}: {word} is a path; name the set instead")
    return said


NETWORK = re.compile(r"network tab|network panel|devtools", re.IGNORECASE)


def network_tabs(found: list[Section]) -> list[str]:
    """Every check that reads the Network tab without opening it in Initial app state (SCRUM-1195)."""
    said: list[str] = []
    for section in checks(found):
        body = section.body
        start = next((i for i, line in enumerate(body) if line.startswith(INITIAL_STATE)), None)
        if start is None:
            continue  # untagged() names the missing Initial app state
        end = start + 1
        while end < len(body) and body[end].strip():
            end += 1
        initial = "\n".join(body[start:end])
        rest = "\n".join(body[:start] + body[end:])
        if NETWORK.search(rest) and "Network** tab" not in initial:
            said.append(f"{section.title}: the Network tab is read but not opened in Initial app state")
    return said


def _nested_follows(body: list[str], start: int, indent: int) -> bool:
    """Return whether the next thing after `start` is a list item indented under `indent`."""
    for line in body[start:]:
        if not line.strip():
            continue
        item = ITEM.match(line)
        if item is None or FENCE.match(line):
            return False
        return len(item.group("indent").expandtabs(4)) > indent
    return False


def checklist(body: list[str]) -> list[str]:
    """Return the body with a result marker after every criterion and nothing else changed."""
    out: list[str] = []
    fenced = False
    # Where the open criterion ends: its last physical line, which a wrapped sentence continues.
    end: int | None = None
    indent = 0

    def close(start: int) -> None:
        nonlocal end, indent
        if end is not None:
            line = out[end].rstrip()
            # A colon at the end of the item is a lead-in only when criteria are nested under it.
            lead_in = line.endswith(":") and _nested_follows(body, start, indent)
            if not lead_in and not any(result in line for result in RESULTS):
                out[end] = line + MARKER
        end = None
        indent = 0

    for index, line in enumerate(body):
        if FENCE.match(line):
            close(index)
            fenced = not fenced
            out.append(line)
            continue
        if fenced:
            out.append(line)
            continue
        if not line.strip() or line.lstrip().startswith("#"):
            close(index)
            out.append(line)
            continue
        item = ITEM.match(line)
        if item:
            close(index)
            out.append(line)
            end = len(out) - 1
            indent = len(item.group("indent").expandtabs(4))
            continue
        out.append(line)
        if end is not None:
            end = len(out) - 1
    close(len(body))
    return out


def _trim(body: list[str]) -> list[str]:
    """Return the body without the blank lines it starts and ends with."""
    while body and not body[0].strip():
        body.pop(0)
    while body and not body[-1].strip():
        body.pop()
    return body


def render(section: Section) -> str:
    """Return one section as the text a ticket takes: the heading, then the marked-up body."""
    return "\n".join(["## " + section.title, "", *_trim(checklist(section.body))])


def render_plain(section: Section) -> str:
    """Return one section as written: the heading, then the body, with no result markers."""
    return "\n".join(["## " + section.title, "", *_trim(list(section.body))])


def _titles(found: list[Section]) -> str:
    """Return the section headings, one per line, for an error or `--list`."""
    return "\n".join("  " + section.title for section in found)


def main(argv: list[str] | None = None, page: Path = PAGE) -> int:
    """Print the requested sections, or the usage, or the headings with `--list`."""
    argv = list(sys.argv[1:] if argv is None else argv)
    found = sections(page.read_text(encoding="utf-8"))
    if argv == ["--list"]:
        print(_titles(found))
        return 0
    if not argv:
        print(USAGE, file=sys.stderr)
        print(_titles(found), file=sys.stderr)
        return 2
    try:
        picked = select(found, argv)
    except LookupError as error:
        print(str(error), file=sys.stderr)
        return 2
    blocks = [render(section) for section in picked]
    # Every plan opens with the start block, as written: it is setup, not a criterion (SCRUM-899).
    start = next((section for section in found if section.title.startswith(PREAMBLE)), None)
    if start is not None and start not in picked:
        blocks.insert(0, render_plain(start))
    print("\n\n".join(blocks))
    return 0


if __name__ == "__main__":
    sys.exit(main())
