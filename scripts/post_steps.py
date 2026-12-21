"""Post a manual check to the round ticket as the comment its tester fills in (SCRUM-1052, SCRUM-1273).

`./dev checks <section>` prints the steps. This script puts them where the tester types the results:
one comment on the manual test ticket, with a marker after every criterion. The tester edits that
comment in place, so the plan and what was seen stay together.

    python scripts/post_steps.py SCRUM-1050 12320 SCRUM-892
    SCRUM-892 test steps added (comment 12321)

The first key is the round ticket that receives the comment. The number is the id of that round's
start block comment: it must already be on the round. The last key is a section of
`docs/manual-checks.md`, usually a ticket key; a heading that names several tickets is found by any
part of its text, the same rule `./dev checks` uses. The comment opens with `Test plan — SCRUM-892`,
then one line: `Shared setup and rules: Start block — SCRUM-1050.` linked to the start block comment,
then the section's steps. A missing start block, or a number that is not its comment, stops the script
and sends nothing.

The start block — `## Every test plan starts here` — goes on the round ticket once, and only when a
person asks for it (SCRUM-1070):

    python scripts/post_steps.py --startup SCRUM-1050
    SCRUM-1050 start block added (comment 12320)

One key and no section: the block is the same for every section, so a round carries it once rather
than once per tested ticket. Its comment opens with `Start block — SCRUM-1050`, and the script prints
its comment id for the next `./dev steps` call.

The comment opens with `Test plan — SCRUM-892`. A second run finds that line and updates the comment
rather than adding a second copy, so a round carries one comment per section. Each output line ends
with the comment id, `(comment <id>)`, when Jira returns it; a POST answer with no id keeps the old
line. The note carries no `[agent]` marker: the tester's own account posts it, so it is that person's
note.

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
USAGE = (
    "usage: python scripts/post_steps.py SCRUM-<round> <startup-comment-id> SCRUM-<tested>\n"
    "       python scripts/post_steps.py --startup SCRUM-<round>"
)
VARIABLES = ("JIRA_DOMAIN", "JIRA_EMAIL", "JIRA_API_TOKEN")
KEY = re.compile(r"^SCRUM-\d+$")
COMMENT_ID = re.compile(r"^\d+$")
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
    """Return the round key, the start block comment id and the section to post, or refuse."""
    if len(argv) != 3:
        raise Refused(USAGE)
    first, number, last = argv
    round_key, tested = first.upper(), last.upper()
    for key in (round_key, tested):
        if not KEY.match(key):
            raise Refused(f"'{key}' is not a ticket key. {USAGE}")
    if not COMMENT_ID.match(number):
        raise Refused(f"'{number}' is not a comment id. {USAGE}")
    return round_key, number, tested


def setup_key(argv: list[str]) -> str:
    """Return the round key the start block goes on, or refuse; the block needs no section."""
    if len(argv) != 1:
        raise Refused(USAGE)
    key = argv[0].upper()
    if not KEY.match(key):
        raise Refused(f"'{key}' is not a ticket key. {USAGE}")
    return key


def marker(tested: str) -> str:
    """Return the line the comment opens with, so a second run finds it again."""
    return f"Test plan — {tested}"


def setup_marker(round_key: str) -> str:
    """Return the line the start block's comment opens with, so a second run finds it again."""
    return f"Start block — {round_key}"


def pointer(round_key: str, startup_id: str, jira: str) -> dict:
    """Return the line that links a section comment to its round's start block comment."""
    href = f"{jira}/browse/{round_key}?focusedCommentId={startup_id}"
    return {
        "type": "paragraph",
        "content": [
            {"type": "text", "text": "Shared setup and rules: "},
            {
                "type": "text",
                "text": setup_marker(round_key),
                "marks": [{"type": "link", "attrs": {"href": href}}],
            },
            {"type": "text", "text": "."},
        ],
    }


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


def comment(tested: str, startup: tuple[str, str, str], page: Path = PAGE) -> dict:
    """Return the comment body: the marker line, the start block pointer, then the section's steps."""
    round_key, startup_id, jira = startup
    found = manual_checks.sections(page.read_text(encoding="utf-8"))
    try:
        picked = manual_checks.select(found, [tested])
    except LookupError as error:
        raise Refused(str(error)) from error
    content = [
        {"type": "heading", "attrs": {"level": 2}, "content": inline(marker(tested))},
        pointer(round_key, startup_id, jira),
    ]
    content.extend(blocks("\n\n".join(manual_checks.render(section) for section in picked)))
    return {"type": "doc", "version": 1, "content": content}


def setup_comment(round_key: str, page: Path = PAGE) -> dict:
    """Return the start block as one comment: markers off, since setup is not a criterion."""
    found = manual_checks.sections(page.read_text(encoding="utf-8"))
    start = next((section for section in found if section.title.startswith(manual_checks.PREAMBLE)), None)
    if start is None:
        raise Refused(f"the page has no section that starts '{manual_checks.PREAMBLE}'")
    content = [{"type": "heading", "attrs": {"level": 2}, "content": inline(setup_marker(round_key))}]
    content.extend(blocks(manual_checks.render_plain(start)))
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
        startup = argv[:1] == ["--startup"]
        if startup:
            round_key = setup_key(argv[1:])
        else:
            round_key, startup_id, tested = keys(argv)
        missing = [name for name in VARIABLES if not env.get(name)]
        if missing:
            raise Refused(
                "set " + ", ".join(missing) + " first; scripts/jira-attach.sh says where each value lives"
            )
        host = site(env["JIRA_DOMAIN"])
        base = f"{host}/rest/api/3/issue/{round_key}"
        if startup:
            line, body = setup_marker(round_key), setup_comment(round_key, page)
            added, updated = f"{round_key} start block added", f"{round_key} start block updated"
        else:
            line, body = marker(tested), comment(tested, (round_key, startup_id, host), page)
            added, updated = f"{tested} test steps added", f"{tested} test steps updated"
        answer = send("GET", f"{base}/comment?maxResults=100", None, env)
        if not startup:
            block = identify(answer, setup_marker(round_key))
            if block is None:
                raise Refused(f"no start block on {round_key}; run ./dev add-startup {round_key} first")
            if block != startup_id:
                raise Refused(
                    f"comment {startup_id} is not the start block on {round_key}; it is comment {block}"
                )
        found = identify(answer, line)
        if found is None:
            created = send("POST", f"{base}/comment", {"body": body}, env)
            comment_id = created.get("id") if isinstance(created, dict) else None
            said = added
        else:
            send("PUT", f"{base}/comment/{found}", {"body": body}, env)
            comment_id = found
            said = updated
        if comment_id:
            said = f"{said} (comment {comment_id})"
    except Refused as error:
        print(str(error), file=sys.stderr)
        return 2
    print(said)
    return 0


if __name__ == "__main__":
    sys.exit(main())
