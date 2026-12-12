"""Post a manual check to the round ticket as the comment its tester fills in (SCRUM-1052).

`./dev checks <section>` prints the steps. This script puts them where the tester types the results:
one comment on the manual test ticket, with a marker after every criterion. The tester edits that
comment in place, so the plan and what was seen stay together.

    python scripts/post_steps.py SCRUM-1050 SCRUM-892
    SCRUM-892 test steps added

The first key is the round ticket that receives the comment. The second is a section of
`docs/manual-checks.md`, usually a ticket key; a heading that names several tickets is found by any
part of its text, the same rule `./dev checks` uses.

The comment opens with `Test plan — SCRUM-892`. A second run finds that line and updates the comment
rather than adding a second copy, so a round carries one comment per section. The note carries no
`[agent]` marker: the tester's own account posts it, so it is that person's note.

Jira credentials come from the three variables `scripts/jira-attach.sh` documents: `JIRA_DOMAIN`,
`JIRA_EMAIL` and `JIRA_API_TOKEN`. A missing one stops the script and names it.
"""

from __future__ import annotations

import base64
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import manual_checks  # noqa: E402 - the section reader sits beside this script

PAGE = manual_checks.PAGE
USAGE = "usage: python scripts/post_steps.py SCRUM-<round> SCRUM-<tested>"
VARIABLES = ("JIRA_DOMAIN", "JIRA_EMAIL", "JIRA_API_TOKEN")
KEY = re.compile(r"^SCRUM-\d+$")
HEADING = re.compile(r"^(?P<hashes>#{1,6}) (?P<text>.*)$")
ITEM = re.compile(r"^(?P<indent>[ \t]*)(?P<bullet>[-*] |\d+\. )(?P<text>.*)$")
FENCE = re.compile(r"^[ \t]*(?P<fence>```|~~~)")
INLINE = re.compile(
    r"(?P<bold>\*\*.+?\*\*)|(?P<code>`[^`]+`)|(?P<link><https?://[^>\s]+>)"
)


class Refused(Exception):
    """A stop with a sentence for the tester: a bad key, a missing variable, an unknown section."""


def keys(argv: list[str]) -> tuple[str, str]:
    """Return the round key and the section to post, both upper-case, or refuse."""
    if len(argv) != 2:
        raise Refused(USAGE)
    first, second = (argument.upper() for argument in argv)
    for key in (first, second):
        if not KEY.match(key):
            raise Refused(f"'{key}' is not a ticket key. {USAGE}")
    return first, second


def marker(tested: str) -> str:
    """Return the line the comment opens with, so a second run finds it again."""
    return f"Test plan — {tested}"


def inline(text: str) -> list[dict]:
    """Return one line as ADF text nodes: bold, inline code and a bare URL keep their mark."""
    nodes: list[dict] = []
    last = 0
    for match in INLINE.finditer(text):
        if match.start() > last:
            nodes.append({"type": "text", "text": text[last : match.start()]})
        bold, code, link = match.group("bold"), match.group("code"), match.group("link")
        if bold:
            nodes.append({"type": "text", "text": bold[2:-2], "marks": [{"type": "strong"}]})
        elif code:
            nodes.append({"type": "text", "text": code[1:-1], "marks": [{"type": "code"}]})
        else:
            url = link[1:-1]
            nodes.append({"type": "text", "text": url, "marks": [{"type": "link", "attrs": {"href": url}}]})
        last = match.end()
    if last < len(text):
        nodes.append({"type": "text", "text": text[last:]})
    return nodes or [{"type": "text", "text": text}]


def blocks(markdown: str) -> list[dict]:
    """Return the page's text as ADF blocks: headings, paragraphs, lists and fenced code."""
    top: list[dict] = []
    lists: list[tuple[int, dict]] = []  # open lists, outermost first: (indent, node)
    item: dict | None = None  # the item that takes the next paragraph
    paragraph: list[str] = []
    code: list[str] | None = None
    fence = ""

    def holder() -> list[dict]:
        return item["content"] if item is not None and lists else top

    def flush() -> None:
        nonlocal paragraph
        text = " ".join(part.strip() for part in paragraph).strip()
        paragraph = []
        if text:
            holder().append({"type": "paragraph", "content": inline(text)})

    def close() -> None:
        nonlocal item
        flush()
        item = None
        lists.clear()

    for raw in markdown.splitlines():
        line = raw.rstrip()
        if code is not None:
            if line.strip().startswith(fence):
                holder().append({"type": "codeBlock", "content": [{"type": "text", "text": "\n".join(code)}]})
                code = None
            else:
                code.append(raw[3:] if raw.startswith("   ") else raw)
            continue
        opener = FENCE.match(line)
        if opener:
            flush()
            fence = opener.group("fence")
            code = []
            continue
        if not line.strip():
            flush()
            continue
        heading = HEADING.match(line)
        if heading:
            close()
            top.append({"type": "heading", "attrs": {"level": 2}, "content": inline(heading.group("text"))})
            continue
        entry = ITEM.match(line)
        if entry:
            flush()
            indent = len(entry.group("indent").expandtabs(4))
            while lists and indent < lists[-1][0]:
                lists.pop()
                item = None
            if not lists or indent > lists[-1][0]:
                kind = "bulletList" if entry.group("bullet").strip() in "-*" else "orderedList"
                node: dict = {"type": kind, "content": []}
                (item["content"] if item is not None else top).append(node)
                lists.append((indent, node))
            item = {"type": "listItem", "content": []}
            lists[-1][1]["content"].append(item)
            paragraph = [entry.group("text")]
            continue
        if line[:1].isspace() and item is not None:
            paragraph.append(line)
            continue
        close()
        paragraph = [line]
    close()
    return top


def comment(tested: str, page: Path = PAGE) -> dict:
    """Return the comment body: the marker line, then the start block and the section's steps."""
    found = manual_checks.sections(page.read_text(encoding="utf-8"))
    try:
        picked = manual_checks.select(found, [tested])
    except LookupError as error:
        raise Refused(str(error)) from error
    sections = [manual_checks.render(section) for section in picked]
    start = next((section for section in found if section.title.startswith(manual_checks.PREAMBLE)), None)
    if start is not None and start not in picked:
        sections.insert(0, manual_checks.render_plain(start))
    content = [{"type": "heading", "attrs": {"level": 2}, "content": inline(marker(tested))}]
    content.extend(blocks("\n\n".join(sections)))
    return {"type": "doc", "version": 1, "content": content}


def identify(answer: dict, line: str) -> str | None:
    """Return the id of the comment that opens with `line`, or None when the round has none."""
    for note in answer.get("comments", []):
        body = note.get("body")
        if not isinstance(body, dict):
            continue
        first = (body.get("content") or [{}])[0]
        text = "".join(part.get("text", "") for part in first.get("content", []))
        if text.strip() == line:
            return str(note.get("id"))
    return None


def site(value: str) -> str:
    """Return the Jira host from the variable's value, the shape `jira-attach.sh` accepts."""
    for prefix in ("https://", "http://"):
        if value.startswith(prefix):
            value = value[len(prefix) :]
    value = value.rstrip("/")
    if value.endswith(".atlassian.net"):
        value = value[: -len(".atlassian.net")]
    return f"https://{value}.atlassian.net"


def transport(method: str, url: str, payload: dict | None, env: dict) -> dict:
    """Make one Jira request and return its answer; a refusal carries Jira's own words."""
    token = base64.b64encode(f"{env['JIRA_EMAIL']}:{env['JIRA_API_TOKEN']}".encode()).decode()
    request = urllib.request.Request(
        url,
        data=None if payload is None else json.dumps(payload).encode(),
        method=method,
        headers={
            "Authorization": f"Basic {token}",
            "Accept": "application/json",
            "Content-Type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as answer:
            return json.loads(answer.read() or b"{}")
    except urllib.error.HTTPError as error:
        said = error.read().decode(errors="replace").strip()
        raise Refused(f"Jira refused {method} {url}: {error.code} {said}") from error
    except urllib.error.URLError as error:
        raise Refused(f"{url} did not answer: {error.reason}") from error


def main(argv: list[str] | None = None, page: Path = PAGE, env: dict | None = None, send=transport) -> int:
    """Post or update the comment, print what happened, and return the exit status."""
    argv = list(sys.argv[1:] if argv is None else argv)
    env = dict(os.environ if env is None else env)
    try:
        round_key, tested = keys(argv)
        missing = [name for name in VARIABLES if not env.get(name)]
        if missing:
            raise Refused(
                "set " + ", ".join(missing) + " first; scripts/jira-attach.sh says where each value lives"
            )
        body = comment(tested, page)
        base = f"{site(env['JIRA_DOMAIN'])}/rest/api/3/issue/{round_key}"
        answer = send("GET", f"{base}/comment?maxResults=100", None, env)
        found = identify(answer, marker(tested))
        if found is None:
            send("POST", f"{base}/comment", {"body": body}, env)
            said = f"{tested} test steps added"
        else:
            send("PUT", f"{base}/comment/{found}", {"body": body}, env)
            said = f"{tested} test steps updated"
    except Refused as error:
        print(str(error), file=sys.stderr)
        return 2
    print(said)
    return 0


if __name__ == "__main__":
    sys.exit(main())
