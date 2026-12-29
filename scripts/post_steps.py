"""Write a manual check into a key test ticket's description (SCRUM-1052, SCRUM-1273, SCRUM-1348).

`./dev checks <section>` prints the steps. This script puts them where the tester types the results:
the description of the key test ticket, with a marker after every criterion. The tester edits that
description in place, so the plan and what was seen stay together.

    python scripts/post_steps.py SCRUM-1050 SCRUM-892 SCRUM-1103
    SCRUM-1103 test steps added

The first key is the master test ticket of the round: its description must already hold the setup
block. The second argument names a section of `docs/manual-checks.md`, usually a ticket key; a
heading that names several tickets is found by any part of its text, the same rule `./dev checks`
uses. The last key is the key test ticket that receives the description, because it changes most.
The description opens with `[agent]`, then one line: `For environment setup see SCRUM-1050.` linked
to the master ticket, then a stamp line: `Steps updated <date time> PST, docs at develop <short hash>.`
(SCRUM-1388), then the section's steps. A second run finds that pointer line and keeps every block
before it (the first line as the tester left it), then writes the pointer, the stamp and the steps
again.
A missing master setup block stops the script and sends nothing.

The setup block — `## Every test plan starts here` — goes into the master ticket's description once,
and only when a person asks for it (SCRUM-1070):

    python scripts/post_steps.py --startup SCRUM-1050
    SCRUM-1050 start block added

One key and no section: the block is the same for every key, so the master carries it once rather
than once per key test ticket. The block starts at the heading `Start block — SCRUM-1050` and a
second run replaces only that section, up to the next heading or the end of the description.

The first load writes `[agent]` on line 1. The tester may remove it when they start their results,
and a later run keeps line 1 as it is. A later run replaces the steps, so the tester's marks in the
steps are lost; the agent runs the script again only at key start or when the owner asks.

Jira credentials come from the three variables `scripts/jira-attach.sh` documents: `JIRA_DOMAIN`,
`JIRA_EMAIL` and `JIRA_API_TOKEN`. A missing one stops the script and names it.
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
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import manual_checks  # noqa: E402 - the section reader sits beside this script

PAGE = manual_checks.PAGE
USAGE = (
    "usage: python scripts/post_steps.py SCRUM-<master> SCRUM-<key-section> SCRUM-<key-ticket>\n"
    "       python scripts/post_steps.py --startup SCRUM-<master>"
)
VARIABLES = ("JIRA_DOMAIN", "JIRA_EMAIL", "JIRA_API_TOKEN")
KEY = re.compile(r"^SCRUM-\d+$")
AGENT = "[agent]"
POINTER = "For environment setup see "
HEADING = re.compile(r"^(?P<hashes>#{1,6}) (?P<text>.*)$")
ITEM = re.compile(r"^(?P<indent>[ \t]*)(?P<bullet>[-*] |\d+\. )(?P<text>.*)$")
FENCE = re.compile(r"^[ \t]*(?P<fence>```|~~~)")
INLINE = re.compile(
    r"(?P<bold>\*\*.+?\*\*)"
    r"|(?P<italic>\*(?!\*)[^*\n]+\*(?!\*))"
    r"|(?P<code>`[^`]+`)"
    r"|(?P<link>\[(?P<label>[^\]]+)\]\((?P<href>[^)\s]+)\))"
    r"|(?P<auto><https?://[^>\s]+>)"
)


class Refused(Exception):
    """A stop with a sentence for the tester: a bad key, a missing variable, an unknown section."""


def keys(argv: list[str]) -> tuple[str, str, str]:
    """Return the master key, the section and the key test ticket, or refuse."""
    if len(argv) != 3:
        raise Refused(USAGE)
    first, section, last = argv
    master, ticket = first.upper(), last.upper()
    for key in (master, ticket):
        if not KEY.match(key):
            raise Refused(f"'{key}' is not a ticket key. {USAGE}")
    if not section.strip():
        raise Refused(USAGE)
    return master, section, ticket


def setup_key(argv: list[str]) -> str:
    """Return the master key the setup block goes on, or refuse; the block needs no section."""
    if len(argv) != 1:
        raise Refused(USAGE)
    key = argv[0].upper()
    if not KEY.match(key):
        raise Refused(f"'{key}' is not a ticket key. {USAGE}")
    return key


def setup_marker(master: str) -> str:
    """Return the heading the setup block starts with, so a second run finds and replaces it."""
    return f"Start block — {master}"


def text_of(node: dict) -> str:
    """Return every word in an ADF node, in order."""
    parts = [node.get("text", "")]
    for child in node.get("content", []) or []:
        parts.append(text_of(child))
    return "".join(parts)


def pointer(master: str, jira: str) -> dict:
    """Return the line that links a key test ticket to its master ticket's setup block."""
    href = f"{jira}/browse/{master}"
    return {
        "type": "paragraph",
        "content": [
            {"type": "text", "text": POINTER},
            {
                "type": "text",
                "text": master,
                "marks": [{"type": "link", "attrs": {"href": href}}],
            },
            {"type": "text", "text": "."},
        ],
    }


def agent_line() -> dict:
    """Return the marker paragraph that opens the agent's first write to a description."""
    return {"type": "paragraph", "content": [{"type": "text", "text": AGENT}]}


def checkout_hash() -> str:
    """Return the short hash of the checkout the script ran from (SCRUM-1388)."""
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            capture_output=True,
            text=True,
            check=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return "unknown"
    return result.stdout.strip() or "unknown"


def stamp_line(sha: str | None = None, moment: datetime | None = None) -> str:
    """Return the line that says when the steps were written and from which checkout."""
    when = (moment or datetime.now().astimezone()).astimezone()
    zone = when.tzname() or "UTC"
    short = sha if sha is not None else checkout_hash()
    return f"Steps updated {when:%Y-%m-%d %H:%M} {zone}, docs at develop {short}."


def stamp() -> dict:
    """Return the stamp paragraph under the pointer line (SCRUM-1388)."""
    return {"type": "paragraph", "content": [{"type": "text", "text": stamp_line()}]}


def _marked(node: dict, kind: str, attrs: dict | None = None) -> None:
    """Give one text node a mark it does not carry yet."""
    marks = node.setdefault("marks", [])
    if not any(mark["type"] == kind for mark in marks):
        marks.append({"type": kind, **({"attrs": attrs} if attrs else {})})


def _inline(text: str) -> list[dict]:
    """Return the nodes for a line, so one mark can hold another, like code inside bold."""
    nodes: list[dict] = []
    last = 0
    for match in INLINE.finditer(text):
        if match.start() > last:
            nodes.append({"type": "text", "text": text[last : match.start()]})
        bold, italic = match.group("bold"), match.group("italic")
        code, link, auto = match.group("code"), match.group("link"), match.group("auto")
        if bold:
            inner = _inline(bold[2:-2])
            for node in inner:
                _marked(node, "strong")
            nodes.extend(inner)
        elif italic:
            inner = _inline(italic[1:-1])
            for node in inner:
                _marked(node, "em")
            nodes.extend(inner)
        elif code:
            nodes.append({"type": "text", "text": code[1:-1], "marks": [{"type": "code"}]})
        elif link:
            label, href = match.group("label"), match.group("href")
            inner = _inline(label)
            if href.startswith(("http://", "https://", "mailto:")):
                for node in inner:
                    _marked(node, "link", {"href": href})
            nodes.extend(inner)
        else:
            url = auto[1:-1]
            nodes.append({"type": "text", "text": url, "marks": [{"type": "link", "attrs": {"href": url}}]})
        last = match.end()
    if last < len(text):
        nodes.append({"type": "text", "text": text[last:]})
    return nodes


def inline(text: str) -> list[dict]:
    """Return one line as ADF text nodes: bold, italic, code, links and a bare URL keep their mark."""
    nodes = _inline(text)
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
        if paragraph and (item is not None or not lists):
            paragraph.append(line)
            continue
        close()
        paragraph = [line]
    close()
    return top


def _content(answer: dict) -> list[dict]:
    """Return the ADF blocks of an issue's description, or an empty list when it has none."""
    return ((answer.get("fields") or {}).get("description") or {}).get("content") or []


def _has_heading(content: list[dict], text: str) -> bool:
    """Return whether one top-level heading carries this text."""
    return any(node.get("type") == "heading" and text_of(node).strip() == text for node in content)


def setup_nodes(master: str, page: Path = PAGE) -> list[dict]:
    """Return the start block as description blocks: its heading, then the block with no markers."""
    found = manual_checks.sections(page.read_text(encoding="utf-8"))
    start = next((section for section in found if section.title.startswith(manual_checks.PREAMBLE)), None)
    if start is None:
        raise Refused(f"the page has no section that starts '{manual_checks.PREAMBLE}'")
    content = [
        {"type": "heading", "attrs": {"level": 2}, "content": inline(setup_marker(master))},
    ]
    content.extend(blocks(manual_checks.render_plain(start)))
    return content


def steps_nodes(master: str, section: str, jira: str, page: Path = PAGE) -> list[dict]:
    """Return the pointer line and the section's steps, with a marker after every criterion."""
    found = manual_checks.sections(page.read_text(encoding="utf-8"))
    try:
        picked = manual_checks.select(found, [section])
    except LookupError as error:
        raise Refused(str(error)) from error
    content = [pointer(master, jira), stamp()]
    content.extend(blocks("\n\n".join(manual_checks.render(picked_section) for picked_section in picked)))
    return content


def insert_setup(content: list[dict], master: str, page: Path = PAGE) -> tuple[list[dict], str]:
    """Return the description with the setup block added or replaced, and whether it was added."""
    marker = setup_marker(master)
    new = setup_nodes(master, page)
    start = next(
        (
            index
            for index, node in enumerate(content)
            if node.get("type") == "heading" and text_of(node).strip() == marker
        ),
        None,
    )
    if start is None:
        return [*content, *new], "added"
    end = next(
        (index for index in range(start + 1, len(content)) if content[index].get("type") == "heading"),
        len(content),
    )
    return [*content[:start], *new, *content[end:]], "updated"


def insert_steps(
    content: list[dict], master: str, section: str, jira: str, page: Path = PAGE
) -> tuple[list[dict], str]:
    """Return the key description with the pointer and steps added or replaced, and what happened."""
    needed = steps_nodes(master, section, jira, page)
    start = next(
        (
            index
            for index, node in enumerate(content)
            if node.get("type") == "paragraph" and text_of(node).startswith(POINTER)
        ),
        None,
    )
    if start is None:
        return [agent_line(), *needed], "added"
    # Everything before the pointer stays, so line 1 is the tester's line after they edit it.
    return [*content[:start], *needed], "updated"


def document(content: list[dict]) -> dict:
    """Return a complete ADF description document for the given blocks."""
    return {"type": "doc", "version": 1, "content": content}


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
    """Write the description, print what happened, and return the exit status."""
    argv = list(sys.argv[1:] if argv is None else argv)
    env = dict(os.environ if env is None else env)
    try:
        startup = argv[:1] == ["--startup"]
        if startup:
            master = setup_key(argv[1:])
        else:
            master, section, ticket = keys(argv)
        missing = [name for name in VARIABLES if not env.get(name)]
        if missing:
            raise Refused(
                "set " + ", ".join(missing) + " first; scripts/jira-attach.sh says where each value lives"
            )
        host = site(env["JIRA_DOMAIN"])
        if startup:
            base = f"{host}/rest/api/3/issue/{master}"
            content, state = insert_setup(_content(send("GET", f"{base}?fields=description", None, env)), master, page)
            send("PUT", base, {"fields": {"description": document(content)}}, env)
            said = f"{master} start block {state}"
        else:
            master_base = f"{host}/rest/api/3/issue/{master}"
            if not _has_heading(
                _content(send("GET", f"{master_base}?fields=description", None, env)), setup_marker(master)
            ):
                raise Refused(f"no start block on {master}; run ./dev add-startup {master} first")
            base = f"{host}/rest/api/3/issue/{ticket}"
            content, state = insert_steps(
                _content(send("GET", f"{base}?fields=description", None, env)),
                master,
                section,
                host,
                page,
            )
            send("PUT", base, {"fields": {"description": document(content)}}, env)
            said = f"{ticket} test steps {state}"
    except Refused as error:
        print(str(error), file=sys.stderr)
        return 2
    print(said)
    return 0


if __name__ == "__main__":
    sys.exit(main())
