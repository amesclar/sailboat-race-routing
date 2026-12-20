"""Run the browser suite and report one line per ticket (SCRUM-1064).

    python3 scripts/regression.py SCRUM-1050
    SCRUM-1060 - pass
    SCRUM-1061 - pass

`apps/web/e2e/tickets.json` names every ticket the suite covers and the spec that covers it, or
`eyes only` for a ticket a person must look at. The suite runs once, and each ticket gets one line:
`SCRUM-nnn - pass`, `- fail`, or `- questionable` when the answer needs eyes or a spec was skipped.

`--post` sends that text to the round ticket as one comment, marked `[agent]` on the first line
(owner decision, SCRUM-1059 question 3). Without it nothing is written. The script never closes a
ticket: the tester reads the comment and closes it.

A spec with no registry entry stops the run before the suite starts, so a new spec cannot be added
without naming the ticket it covers.
"""

from __future__ import annotations

import base64
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "apps" / "web"
SUITE = WEB / "e2e"
REGISTRY = SUITE / "tickets.json"
EYES = "eyes only"
FAILED = "failed"
TIMED_OUT = "timedOut"
USAGE = "usage: python3 scripts/regression.py SCRUM-<round> [--post]"
KEY = re.compile(r"^SCRUM-\d+$")
VARIABLES = ("JIRA_DOMAIN", "JIRA_EMAIL", "JIRA_API_TOKEN")


class Refused(Exception):
    """A stop with a sentence for the operator: a bad key, a broken registry, a missing token."""


def load_registry(path: Path = REGISTRY) -> list[dict[str, str]]:
    """The registry as a list of `{ticket, cover}`, refused when it cannot be trusted."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as error:
        raise Refused(f"no registry at {path.relative_to(ROOT)}") from error
    entries = data.get("tickets")
    if not isinstance(entries, list) or not entries:
        raise Refused(f"{path.relative_to(ROOT)} has no tickets")
    seen: set[str] = set()
    for entry in entries:
        ticket = entry.get("ticket", "")
        cover = entry.get("cover", "")
        if not KEY.match(ticket):
            raise Refused(f"'{ticket}' is not a ticket key")
        if ticket in seen:
            raise Refused(f"{ticket} is in the registry twice")
        seen.add(ticket)
        if not cover:
            raise Refused(f"{ticket} names no cover")
    return entries


def spec_files(directory: Path = SUITE) -> list[str]:
    """The spec files beside the registry, by file name."""
    return sorted(path.name for path in directory.glob("*.spec.ts"))


def unregistered(entries: list[dict[str, str]], specs: list[str]) -> list[str]:
    """Specs no ticket names, and covers whose file is gone: both stop a report that would lie."""
    named = {entry["cover"] for entry in entries if entry["cover"] != EYES}
    missing = [spec for spec in specs if spec not in named]
    absent = sorted(cover for cover in named if cover not in specs)
    return [*(f"{spec} has no ticket" for spec in missing), *(f"{cover} is not a spec" for cover in absent)]


def parse_results(output: str) -> dict[str, str]:
    """Per spec file, the worst answer the run gave: `pass`, `fail`, or `questionable`."""
    try:
        report = json.loads(output)
    except json.JSONDecodeError as error:
        raise Refused(f"the suite printed no JSON report: {error}") from error
    answers: dict[str, str] = {}

    def note(cover: str, statuses: list[str]) -> None:
        # The report names a spec by its path from the config directory (`e2e/smoke.spec.ts`); the
        # registry names the file alone, so the name is what both sides share.
        cover = Path(cover).name
        if any(status in (FAILED, TIMED_OUT) for status in statuses):
            answer = "fail"
        elif "passed" in statuses:
            answer = "pass"
        else:
            answer = "questionable"
        if answers.get(cover) != "fail":
            answers[cover] = answer

    def walk(suite: dict, cover: str) -> None:
        cover = suite.get("file") or cover
        for spec in suite.get("specs", []):
            statuses = [
                result.get("status", "")
                for test in spec.get("tests", [])
                for result in test.get("results", [])
            ]
            note(spec.get("file") or cover, statuses)
        for child in suite.get("suites", []):
            walk(child, cover)

    for suite in report.get("suites", []):
        walk(suite, "")
    return answers


def verdicts(entries: list[dict[str, str]], results: dict[str, str]) -> list[tuple[str, str]]:
    """One verdict per registry entry, by ticket, in registry order."""
    verdicts = []
    for entry in entries:
        cover = entry["cover"]
        answer = "questionable" if cover == EYES else results.get(cover, "fail")
        verdicts.append((entry["ticket"], answer))
    return verdicts


def report_lines(pairs: list[tuple[str, str]]) -> list[str]:
    """The comment's body: one line per ticket, in the order the registry lists them."""
    return [f"{ticket} - {answer}" for ticket, answer in pairs]


def run_suite(directory: Path = WEB) -> dict[str, str]:
    """Run the suite once and read its JSON report, from the folder that holds the config."""
    completed = subprocess.run(  # noqa: S603 - the fixed command, in this repository
        ["npx", "playwright", "test", "--reporter=json"],
        cwd=directory,
        capture_output=True,
        text=True,
        check=False,
    )
    if not completed.stdout.strip():
        raise Refused(f"the suite printed nothing; stderr was:\n{completed.stderr.strip()}")
    return parse_results(completed.stdout)


def credentials() -> tuple[str, str, str]:
    """The three variables `scripts/jira-attach.sh` documents, or a stop naming the missing one."""
    values = tuple(os.environ.get(name, "") for name in VARIABLES)
    for name, value in zip(VARIABLES, values, strict=True):
        if not value:
            raise Refused(f"set {name} in your shell profile, then run this again")
    return values  # type: ignore[return-value]


def post(round_key: str, body: str) -> str:
    """Add one comment to the round ticket, marked `[agent]`, and return Jira's answer."""
    domain, email, token = credentials()
    domain = domain.removeprefix("https://").removeprefix("http://").rstrip("/").removesuffix(".atlassian.net")
    text = "[agent]\n" + body
    document = {
        "type": "doc",
        "version": 1,
        "content": [
            {"type": "paragraph", "content": [{"type": "text", "text": line}]} if line else {"type": "paragraph"}
            for line in text.split("\n")
        ],
    }
    request = urllib.request.Request(  # noqa: S310 - the address is the one in JIRA_DOMAIN
        f"https://{domain}.atlassian.net/rest/api/3/issue/{round_key}/comment",
        data=json.dumps({"body": document}).encode("utf-8"),
        headers={
            "Authorization": "Basic "
            + base64.b64encode(f"{email}:{token}".encode()).decode(),
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:  # noqa: S310
            return f"comment posted to {round_key} ({response.status})"
    except urllib.error.HTTPError as error:
        raise Refused(f"Jira refused the comment: {error.code} {error.read().decode()}") from error
    except urllib.error.URLError as error:
        raise Refused(f"Jira did not answer: {error.reason}") from error


def main(argv: list[str] | None = None) -> int:
    arguments = (argv if argv is not None else sys.argv[1:])
    keys = [argument for argument in arguments if not argument.startswith("--")]
    unknown = [argument for argument in arguments if argument.startswith("--") and argument != "--post"]
    try:
        if len(keys) != 1 or unknown:
            raise Refused(USAGE)
        round_key = keys[0].upper()
        if not KEY.match(round_key):
            raise Refused(f"'{round_key}' is not a ticket key. {USAGE}")

        entries = load_registry()
        problems = unregistered(entries, spec_files())
        if problems:
            raise Refused("the registry and the specs disagree:\n  " + "\n  ".join(problems))

        pairs = verdicts(entries, run_suite())
        body = "\n".join(report_lines(pairs))
        print(body)
        if "--post" in arguments:
            print(post(round_key, body))
        return 0 if all(answer != "fail" for _, answer in pairs) else 1
    except Refused as error:
        print(f"regression: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
