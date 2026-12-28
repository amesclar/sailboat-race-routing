"""Check a manual round's keys before testing starts (SCRUM-1414).

The pre-flight check reads `docs/manual-checks.md`, `fixtures/data/manifest.json` and the round
record (`docs/manual-rounds.json`). It reports four kinds of finding for each key:

    python scripts/preflight.py                       # every key section on the page
    python scripts/preflight.py --round SCRUM-1088    # the keys of that round, in run order
    python scripts/preflight.py SCRUM-1355 SCRUM-1270 # the keys named

- data: every set a key loads exists in the manifest, names the key in its tickets and matches the
  System setup label; a key that needs no set says so.
- execution: every step has a bold Action with a screen or control to start from, an Expected
  result, and the section has its Goal, System setup and Initial app state.
- command: every `./dev` command exists in `./dev help`, and no step or the start block names the
  old develop-freeze model or a bare `git switch develop` / `pull develop`.
- overlap: two keys ask for the same validation; the earlier key keeps it and the later step trims.

It exits 0 when every key passes, 1 when there is any finding, and 2 on bad usage. Record the
result on the key or master test ticket before the key starts; run it before the round opens and
again at each key start.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import manual_checks
import round as manual_round
import testdata

ROOT = Path(__file__).resolve().parents[1]
DEV = ROOT / "dev"
USAGE = "usage: python scripts/preflight.py [--round SCRUM-<master> | KEY ...]"
PREAMBLE = "Every test plan starts here"
NEEDS_NO_SET = "needs no test data set"

DEV_COMMAND = re.compile(r"\./dev ([a-z][a-z0-9-]*)")
DEV_HELP_LINE = re.compile(r"^[ \t]{0,4}([a-z][a-z0-9-]*)\s", re.MULTILINE)
LOAD = re.compile(r"\./dev\s+data\s+load\s+([A-Za-z0-9_.-]+)")
ACTION_LABEL = "**Action:**"
EXPECTED_LABEL = "**Expected:**"
STEP = re.compile(r"^(?P<number>\d+)\.\s+(?P<text>.*)$")
UI_ANCHOR = re.compile(
    r"\*\*[^*]+\*\*|`[^`]+`|"
    r"\b(?:buttons?|fields?|tabs?|modals?|drawers?|panels?|lists?|charts?|screens?|pages?|"
    r"menus?|rows?|cards?|box(?:es)?|checkboxes?|sliders?|dialogs?|forms?|folds?|"
    r"sections?|sheets?|bars?|tables?|columns?|controls?|headers?|headings?|labels?)\b",
    re.IGNORECASE,
)
OLD_MODEL = (
    re.compile(r"develop is frozen while this round is open", re.IGNORECASE),
    re.compile(r"develop is frozen by manual round", re.IGNORECASE),
)
STALE_BRANCH = (
    re.compile(r"git\s+(?:switch|checkout)\s+develop\b", re.IGNORECASE),
    re.compile(r"git\s+pull\b[^`\n]*\bdevelop\b", re.IGNORECASE),
    re.compile(r"\bpull develop\b", re.IGNORECASE),
)
STOP_WORDS = frozenset(
    "the a an and or to of in on for with is are it its that this then at as by be from into "
    "you your look press open shows show show that there does not no".split()
)


class Step:
    """One numbered step: its number, title and full text."""

    def __init__(self, number: int, title: str, text: str) -> None:
        self.number = number
        self.title = title
        self.text = text

    def label_text(self, label: str, next_label: str = "") -> str:
        """The text after a step label, up to the next label when one is named."""
        start = self.text.find(label)
        if start < 0:
            return ""
        rest = self.text[start + len(label) :]
        if next_label:
            end = rest.find(next_label)
            if end >= 0:
                rest = rest[:end]
        return rest.strip()


def dev_commands(dev_text: str) -> set[str]:
    """Every command named by `./dev help`."""
    start = dev_text.find("usage: ./dev <command>")
    end = dev_text.find("TEXT", start) if start >= 0 else -1
    block = dev_text[start:end] if start >= 0 and end >= 0 else dev_text
    return set(DEV_HELP_LINE.findall(block))


def steps(section: manual_checks.Section) -> list[Step]:
    """The numbered steps of a section, with wrapped lines kept in the same step."""
    found: list[Step] = []
    number: int | None = None
    lines: list[str] = []
    title = ""

    def close() -> None:
        if number is not None:
            found.append(Step(number, title, "\n".join(lines).strip()))

    for line in section.body:
        matched = STEP.match(line)
        if matched:
            close()
            number = int(matched.group("number"))
            title = re.sub(r"^\*\*(.+?)\*\*.*$", r"\1", matched.group("text")).strip()
            lines = [line]
        elif number is not None:
            if line.startswith("## ") or line.startswith("Covered by "):
                close()
                number = None
                lines = []
            else:
                lines.append(line)
    close()
    return found


def has_data_problem(
    section: manual_checks.Section,
    keys: list[str],
    manifest: list[testdata.Set],
) -> list[str]:
    """The data readiness findings for one key section."""
    said: list[str] = []
    text = "\n".join(section.body)
    loads = LOAD.findall(text)
    label = ""
    for line in section.body:
        matched = manual_checks.LABEL.match(line)
        if matched:
            label = matched.group("label")
            break
    if not loads and NEEDS_NO_SET in text.casefold():
        return said
    if not loads:
        said.append(
            "data: no set is loaded; name ./dev data load <id> or write "
            f"'{NEEDS_NO_SET}'"
        )
    by_id = {entry.id: entry for entry in manifest}
    loaded = []
    for identifier in dict.fromkeys(loads):
        entry = by_id.get(identifier)
        if entry is None:
            said.append(f"data: set '{identifier}' is not in fixtures/data/manifest.json")
            continue
        loaded.append(entry)
        if not any(key in entry.tickets for key in keys):
            said.append(f"data: set '{identifier}' does not list {', '.join(keys)} in its tickets")
    if not label:
        said.append("data: System setup names no data label such as `Imported from <file>.gpx`")
    elif loaded:
        if not any(entry.label == label for entry in loaded):
            said.append(
                f"data: System setup label '{label}' does not match a loaded set "
                f"({', '.join(entry.id for entry in loaded)})"
            )
    elif not any(entry.label == label for entry in manifest):
        said.append(f"data: System setup label '{label}' matches no set in the manifest")
    return said


def execution_problems(section: manual_checks.Section) -> list[str]:
    """The step execution findings for one key section."""
    said: list[str] = []
    said.extend(f"execution: {line}" for line in manual_checks.goalless([section]))
    said.extend(f"execution: {line}" for line in manual_checks.untagged([section]))
    found_steps = steps(section)
    if not found_steps:
        said.append("execution: the section has no numbered steps")
    for step in found_steps:
        action = step.label_text(ACTION_LABEL, EXPECTED_LABEL)
        expected = step.label_text(EXPECTED_LABEL)
        if ACTION_LABEL not in step.text:
            said.append(f"execution: step {step.number} has no **Action:**")
        elif not action:
            said.append(f"execution: step {step.number} has an empty **Action:**")
        elif not UI_ANCHOR.search(action):
            said.append(
                f"execution: step {step.number} Action names no screen, fold, button or field"
            )
        if EXPECTED_LABEL not in step.text:
            said.append(f"execution: step {step.number} has no **Expected:**")
        elif not expected:
            said.append(f"execution: step {step.number} has an empty **Expected:**")
    # A numbered step list starts at 1 and runs without a gap.
    numbers = [step.number for step in found_steps]
    if numbers and numbers != list(range(1, len(numbers) + 1)):
        said.append(f"execution: step numbers are {numbers}, not 1 to {len(numbers)}")
    return said


def command_problems(
    section: manual_checks.Section,
    commands: set[str],
    start: manual_checks.Section | None,
) -> list[str]:
    """The command-reference findings in one section and in the shared start block."""
    said: list[str] = []
    blocks = [("section", section)]
    if start is not None and start.title != section.title:
        blocks.insert(0, ("start block", start))
    for where, block in blocks:
        local: list[str] = []
        for line in block.body:
            for command in DEV_COMMAND.findall(line):
                if command not in commands:
                    local.append(f"command: {where} names './dev {command}', which help does not list")
            if any(pattern.search(line) for pattern in OLD_MODEL):
                local.append(
                    f"command: {where} names the old develop-freeze model; "
                    "the round tests a testing/<version> branch and develop stays open"
                )
            if any(pattern.search(line) for pattern in STALE_BRANCH):
                local.append(
                    f"command: {where} names a bare develop branch operation; "
                    "rounds test the testing branch (or ./dev reset chooses it)"
                )
        for finding in dict.fromkeys(local):
            if finding not in said:
                said.append(finding)
    return said


def _words(text: str) -> set[str]:
    cleaned = re.sub(r"[`*_#|]", " ", text.casefold())
    words = re.findall(r"[a-z0-9]+", cleaned)
    return {word for word in words if len(word) >= 3 and word not in STOP_WORDS}


def overlap_problems(
    selected: list[tuple[str, manual_checks.Section]],
) -> list[str]:
    """Duplicate validations across keys, with an owner and a trim suggestion."""
    said: list[str] = []
    entries: list[tuple[str, Step, set[str]]] = []
    order: dict[str, int] = {}
    for index, (key, section) in enumerate(selected):
        order.setdefault(key, index)
        for step in steps(section):
            entries.append((key, step, _words(step.text)))
    for left in range(len(entries)):
        key_a, step_a, words_a = entries[left]
        if len(words_a) < 5:
            continue
        for right in range(left + 1, len(entries)):
            key_b, step_b, words_b = entries[right]
            if key_a == key_b or len(words_b) < 5:
                continue
            shared = words_a & words_b
            union = words_a | words_b
            if len(shared) < 5 or len(shared) / len(union) < 0.72:
                continue
            owner, trim = (key_a, (key_b, step_b)) if order[key_a] <= order[key_b] else (key_b, (key_a, step_a))
            said.append(
                f"overlap: {key_a} step {step_a.number} and {key_b} step {step_b.number} ask the "
                f"same validation; keep it in {owner} and trim step {trim[1].number} from {trim[0]}"
            )
    return said


def report(
    wanted: list[str],
    found: list[manual_checks.Section],
    manifest: list[testdata.Set],
    commands: set[str],
    manifest_problems: list[str] | None = None,
) -> tuple[list[str], int]:
    """Return the report lines and the number of findings."""
    lines: list[str] = []
    findings = 0
    for problem in manifest_problems or []:
        lines.append(f"data: manifest: {problem}")
        findings += 1
    start = next((section for section in found if section.title.startswith(PREAMBLE)), None)
    selected: list[tuple[str, manual_checks.Section]] = []
    for key in wanted:
        matches = [section for section in found if key in manual_checks.keys(section)]
        if len(matches) != 1:
            lines.append(f"{key}: FAIL")
            reason = "no heading names this key" if not matches else "two headings name this key"
            lines.append(f"  execution: {reason}")
            findings += 1
            continue
        selected.append((key, matches[0]))
    overlaps = overlap_problems(selected)
    for key, section in selected:
        said = has_data_problem(section, manual_checks.keys(section) or [key], manifest)
        said.extend(execution_problems(section))
        said.extend(command_problems(section, commands, start))
        for overlap in overlaps:
            if overlap.startswith(f"overlap: {key} ") or f" {key} " in overlap.split(";")[0]:
                said.append(overlap)
        lines.append(f"{key}: {'FAIL' if said else 'PASS'}")
        for line in said:
            lines.append(f"  {line}")
        findings += len(said)
    lines.append(f"preflight: {len(wanted)} keys, {findings} finding(s)")
    return lines, findings


def main(
    argv: list[str] | None = None,
    page: Path = manual_checks.PAGE,
    pool: Path = manual_round.POOL,
    dev: Path = DEV,
    manifest: list[testdata.Set] | None = None,
    manifest_problems: list[str] | None = None,
) -> int:
    """Check the named keys, or the round's keys, or every key on the page."""
    arguments = list(sys.argv[1:] if argv is None else argv)
    found = manual_checks.sections(page.read_text(encoding="utf-8"))
    if arguments[:1] == ["--round"]:
        if len(arguments) != 2:
            print(USAGE, file=sys.stderr)
            return 2
        round_key = arguments[1].upper()
        entry = next((entry for entry in manual_round.rounds(pool) if entry["key"] == round_key), None)
        if entry is None:
            print(f"preflight: no round {round_key} in {pool.name}", file=sys.stderr)
            return 2
        wanted = [item["key"] for item in manual_round.items(entry)]
    elif arguments and arguments[0].startswith("--"):
        print(USAGE, file=sys.stderr)
        return 2
    elif arguments:
        wanted = [argument.upper() for argument in arguments]
    else:
        wanted = []
        for section in manual_checks.checks(found):
            keys = manual_checks.keys(section)
            if keys and all(key not in wanted for key in keys):
                wanted.append(keys[0])
    commands = dev_commands(dev.read_text(encoding="utf-8"))
    entries = manifest if manifest is not None else testdata.sets()
    if manifest_problems is None:
        manifest_problems = testdata.check()
    lines, findings = report(wanted, found, entries, commands, manifest_problems)
    print("\n".join(lines))
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
