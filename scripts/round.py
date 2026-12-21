"""Print a manual round's pool from `docs/manual-rounds.json` (SCRUM-1089, SCRUM-1090).

A round ticket lives in Jira, and a tester has no Jira while they test. This file holds the same pool
in the order it runs, so one command prints it: the key, its priority, the one section that proves it,
and the two blocks that section opens with — its **System setup:** and its **Initial app state:**.

    python scripts/round.py               # every round: a key per line, and any key with no section
    python scripts/round.py SCRUM-1088    # that round's pool, in order, ready to copy

A round's key is accepted in any case (SCRUM-1108), so `scrum-1088` and `Scrum-1088` print the same
round, and the output always names the key in upper case.

A key is never listed with a section. The command finds the section by the heading that names the key,
so a heading that went is named here rather than guessed at, and the command exits 1. One key with two
headings is a problem for the same reason: the lookup must not be a choice.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import manual_checks

ROOT = Path(__file__).resolve().parents[1]
POOL = ROOT / "docs" / "manual-rounds.json"
PAGE = manual_checks.PAGE
USAGE = "usage: python scripts/round.py [SCRUM-<round>]"
MISSING = "(no heading names this key)"


def rounds(path: Path = POOL) -> list[dict]:
    """Every round the pool file holds, in the order it holds them."""
    return json.loads(path.read_text(encoding="utf-8")).get("rounds", [])


def items(entry: dict) -> list[dict]:
    """The round's keys, in run order, each with the name of the group it opens."""
    found = []
    for group in entry.get("groups", []):
        for item in group.get("items", []):
            found.append(dict(item, group=group.get("name", "")))
    return found


def _section(key: str, found: list[manual_checks.Section]) -> manual_checks.Section | None:
    """The one section whose heading names this key, or None when there is not exactly one."""
    matches = [section for section in found if key in manual_checks.keys(section)]
    return matches[0] if len(matches) == 1 else None


def _block(section: manual_checks.Section, prefix: str) -> list[str]:
    """A section's setup or state line with the lines it wraps over, and nothing after them."""
    out: list[str] = []
    for line in section.body:
        if out:
            if not line.strip():
                break
            out.append(line.strip())
        elif line.startswith(prefix):
            out.append(line.strip())
    return out


def problems(entry: dict, found: list[manual_checks.Section]) -> list[str]:
    """Every pool key that cannot be posted, as a sentence that names the empty command."""
    said: list[str] = []
    for item in items(entry):
        if _section(item["key"], found) is None:
            said.append(
                f"{item['key']} has no single heading that names it; "
                f"./dev steps {entry['key']} <start-block-comment-id> {item['key']} has nothing to post"
            )
    return said


def outline(entry: dict, found: list[manual_checks.Section]) -> list[str]:
    """The pool one key per line, with each key's priority and its section."""
    pool = items(entry)
    lines = [f"{entry['key']} — {entry.get('title', '')}: {len(pool)} keys"]
    for number, item in enumerate(pool, 1):
        section = _section(item["key"], found)
        where = section.title if section else MISSING
        lines.append(f"  {number:2}. {item['key']}  {item.get('priority', ''):8} {where}")
    return lines


def report(entry: dict, found: list[manual_checks.Section]) -> list[str]:
    """The pool in order, each key with its priority, its section, its setup and its app state."""
    pool = items(entry)
    lines = [f"{entry['key']} — {entry.get('title', '')}: {len(pool)} keys, ready to copy"]
    group = None
    for number, item in enumerate(pool, 1):
        if item.get("group") and item["group"] != group:
            group = item["group"]
            lines.extend(["", group])
        why = f" — {item['why']}" if item.get("why") else ""
        lines.append(f"{number}. {item['key']} — {item.get('priority', '')}{why}")
        section = _section(item["key"], found)
        if section is None:
            lines.append(f"   section: {MISSING}")
            continue
        lines.append(f"   section: {section.title}")
        for prefix, label in (
            ("**System setup:**", "   System setup: "),
            ("**Initial app state:**", "   Initial app state: "),
        ):
            block = _block(section, prefix)
            if block:
                block[0] = label + block[0][len(prefix):].strip()
                lines.extend(block)
    return lines


def main(argv: list[str] | None = None, page: Path = PAGE, pool: Path = POOL) -> int:
    """Print the round each argument names, or every round's key and section, with the problems."""
    # A key arrives from a terminal line, a chat or a Jira address, in whatever case it was typed,
    # so one form reaches every lookup below (SCRUM-1108).
    argv = [argument.upper() for argument in (sys.argv[1:] if argv is None else argv)]
    found = manual_checks.sections(page.read_text(encoding="utf-8"))
    known = rounds(pool)
    if len(argv) > 1 or (argv and argv[0] not in [entry["key"] for entry in known]):
        print(USAGE, file=sys.stderr)
        return 2
    picked = [entry for entry in known if not argv or entry["key"] == argv[0]]
    blocks = [report(entry, found) if argv else outline(entry, found) for entry in picked]
    said = [line for entry in picked for line in problems(entry, found)]
    print("\n\n".join("\n".join(block) for block in blocks))
    for line in said:
        print(f"round: {line}", file=sys.stderr)
    return 1 if said else 0


if __name__ == "__main__":
    sys.exit(main())
