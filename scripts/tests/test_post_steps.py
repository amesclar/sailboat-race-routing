"""The helper that writes a manual check into a ticket description (SCRUM-1052, SCRUM-1273, SCRUM-1348).

A key test ticket description is the tester's worksheet, so the tests hold the places it must keep:
the `[agent]` first line, the pointer line linked to the master ticket's setup block, one node per
step, the setup block on the master description and unmarked, and code blocks that stay code. No
test reaches Jira: the request is one function, and each case passes its own.
"""

from __future__ import annotations

import contextlib
import io
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import post_steps  # noqa: E402 - the script is imported once its own directory is on the path

ENV = {"JIRA_DOMAIN": "example", "JIRA_EMAIL": "sailor@example.com", "JIRA_API_TOKEN": "token"}
MASTER = "SCRUM-1050"
JIRA = "https://example.atlassian.net"

PAGE = """# Page

## Every test plan starts here

```sh
git switch develop
```

## SCRUM-900 — the box

1. **Click a marker.** Expect:
   - **edit, then Cancel**: nothing changes
2. **A code step.**

   ```sh
   ./dev down
   ```
"""


def temp_page(body: str) -> Path:
    handle = tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8")
    handle.write(body)
    handle.close()
    return Path(handle.name)


def text_of(node: dict) -> str:
    """Return every word in an ADF node, in order."""
    parts = [node.get("text", "")]
    for child in node.get("content", []) or []:
        parts.append(text_of(child))
    return "".join(parts)


def kinds(node: dict) -> list[str]:
    """Return the node types under this one, in order."""
    found = [node.get("type", "")]
    for child in node.get("content", []) or []:
        found.extend(kinds(child))
    return found


def text_nodes(node: dict) -> list[dict]:
    """Return every text node under this one, in order, with its marks."""
    found = [node] if node.get("type") == "text" else []
    for child in node.get("content", []) or []:
        found.extend(text_nodes(child))
    return found


def paragraph(text: str) -> dict:
    return {"type": "paragraph", "content": [{"type": "text", "text": text}]}


def heading(text: str) -> dict:
    return {"type": "heading", "attrs": {"level": 2}, "content": [{"type": "text", "text": text}]}


def description(content: list[dict]) -> dict:
    return {"fields": {"description": {"type": "doc", "version": 1, "content": content}}}


class TheKeys(unittest.TestCase):
    def test_the_master_and_key_ticket_in_any_case_are_upper_case(self) -> None:
        self.assertEqual(
            post_steps.keys(["scrum-1050", "SCRUM-892", "Scrum-1103"]),
            ("SCRUM-1050", "SCRUM-892", "SCRUM-1103"),
        )

    def test_the_section_is_kept_as_given(self) -> None:
        # The section is a heading part, not a ticket key; the lookup folds its case itself.
        self.assertEqual(
            post_steps.keys(["SCRUM-1050", "the box", "SCRUM-1103"]),
            ("SCRUM-1050", "the box", "SCRUM-1103"),
        )

    def test_two_arguments_are_refused_with_the_usage(self) -> None:
        with self.assertRaises(post_steps.Refused) as caught:
            post_steps.keys(["SCRUM-1050", "SCRUM-900"])
        self.assertIn("usage:", str(caught.exception))

    def test_a_word_that_is_not_a_ticket_key_in_the_master_position_is_refused(self) -> None:
        with self.assertRaises(post_steps.Refused) as caught:
            post_steps.keys(["master", "SCRUM-892", "SCRUM-1103"])
        self.assertIn("'MASTER' is not a ticket key", str(caught.exception))

    def test_a_word_that_is_not_a_ticket_key_is_refused(self) -> None:
        with self.assertRaises(post_steps.Refused) as caught:
            post_steps.keys(["SCRUM-1050", "SCRUM-892", "1103"])
        self.assertIn("'1103' is not a ticket key", str(caught.exception))

    def test_an_empty_section_is_refused(self) -> None:
        with self.assertRaises(post_steps.Refused) as caught:
            post_steps.keys(["SCRUM-1050", " ", "SCRUM-1103"])
        self.assertIn("usage:", str(caught.exception))


class TheStartBlock(unittest.TestCase):
    """The block that is setup, not a criterion, and sits in the master description once."""

    def setUp(self) -> None:
        self.page = temp_page(PAGE)
        self.addCleanup(self.page.unlink)

    def test_one_key_names_the_master_and_no_section(self) -> None:
        self.assertEqual(post_steps.setup_key(["scrum-1050"]), "SCRUM-1050")

    def test_a_second_key_is_refused(self) -> None:
        with self.assertRaises(post_steps.Refused) as caught:
            post_steps.setup_key(["SCRUM-1050", "SCRUM-900"])
        self.assertIn("usage:", str(caught.exception))

    def test_a_word_that_is_not_a_key_is_refused(self) -> None:
        with self.assertRaises(post_steps.Refused) as caught:
            post_steps.setup_key(["1050"])
        self.assertIn("'1050' is not a ticket key", str(caught.exception))

    def test_it_opens_with_its_own_heading(self) -> None:
        nodes = post_steps.setup_nodes(MASTER, self.page)
        self.assertEqual(nodes[0]["type"], "heading")
        self.assertEqual(text_of(nodes[0]), "Start block — SCRUM-1050")

    def test_it_carries_the_block_with_no_marker(self) -> None:
        said = text_of({"content": post_steps.setup_nodes(MASTER, self.page)})
        self.assertIn("git switch develop", said)
        self.assertNotIn("✅", said)

    def test_it_is_added_at_the_end_when_the_master_has_no_block(self) -> None:
        content, state = post_steps.insert_setup([paragraph("Goal.")], MASTER, self.page)
        self.assertEqual(state, "added")
        self.assertEqual(text_of(content[0]), "Goal.")
        self.assertEqual(text_of(content[1]), "Start block — SCRUM-1050")
        self.assertIn("git switch develop", text_of({"content": content}))

    def test_a_second_run_replaces_only_the_block_and_keeps_the_rest(self) -> None:
        old = [
            paragraph("Goal."),
            heading("Start block — SCRUM-1050"),
            paragraph("old setup"),
            heading("Summary"),
            paragraph("1. SCRUM-1103 — ❌"),
        ]
        content, state = post_steps.insert_setup(old, MASTER, self.page)
        self.assertEqual(state, "updated")
        said = text_of({"content": content})
        self.assertNotIn("old setup", said)
        self.assertIn("git switch develop", said)
        self.assertEqual(text_of(content[-2]), "Summary")
        self.assertEqual(text_of(content[-1]), "1. SCRUM-1103 — ❌")


class TheDescription(unittest.TestCase):
    def setUp(self) -> None:
        self.page = temp_page(PAGE)
        self.addCleanup(self.page.unlink)

    def insert(self, content: list[dict], section: str = "SCRUM-900") -> tuple[list[dict], str]:
        return post_steps.insert_steps(content, MASTER, section, JIRA, self.page)

    def test_the_first_load_opens_with_the_agent_marker(self) -> None:
        content, state = self.insert([paragraph("Steps load when this key's test starts.")])
        self.assertEqual(state, "added")
        self.assertEqual(text_of(content[0]), "[agent]")
        self.assertEqual(content[0]["type"], "paragraph")

    def test_the_placeholder_is_replaced_by_the_pointer_and_steps(self) -> None:
        said = text_of({"content": self.insert([paragraph("Steps load when this key's test starts.")])[0]})
        self.assertNotIn("Steps load", said)
        self.assertIn("For environment setup see SCRUM-1050.", said)

    def test_the_pointer_links_to_the_master_ticket(self) -> None:
        content, _ = self.insert([])
        second = content[1]
        self.assertEqual(second["type"], "paragraph")
        self.assertEqual(text_of(second), "For environment setup see SCRUM-1050.")
        link = next(node for node in text_nodes(second) if node.get("text") == "SCRUM-1050")
        self.assertEqual(
            link["marks"],
            [{"type": "link", "attrs": {"href": "https://example.atlassian.net/browse/SCRUM-1050"}}],
        )

    # SCRUM-1388: the stamp line sits under the pointer, with the time and the checkout's hash.
    def test_the_stamp_line_sits_under_the_pointer_with_the_checkout_hash(self) -> None:
        content, _ = self.insert([])
        stamp = text_of(content[2])
        self.assertRegex(
            stamp,
            r"^Steps updated \d{4}-\d{2}-\d{2} \d{2}:\d{2} [A-Za-z]{2,5}, docs at develop [0-9a-f]{7,}\.$",
        )
        self.assertIn(f"docs at develop {post_steps.checkout_hash()}.", stamp)

    def test_the_stamp_line_formats_a_given_time_and_hash(self) -> None:
        moment = datetime(2026, 12, 28, 20, 35, tzinfo=timezone(timedelta(hours=-8)))
        self.assertEqual(
            post_steps.stamp_line("abc1234", moment),
            "Steps updated 2026-12-28 20:35 PST, docs at develop abc1234.",
        )

    def test_the_description_carries_no_setup_block(self) -> None:
        # The master ticket holds the block once, not once per key (SCRUM-1070).
        content, _ = self.insert([])
        self.assertNotIn("git switch develop", text_of({"content": content}))
        self.assertNotIn("Every test plan starts here", text_of({"content": content}))

    def test_every_criterion_carries_the_three_markers(self) -> None:
        content, _ = self.insert([])
        said = text_of({"content": content})
        self.assertIn("nothing changes ✅ / ❌ / ⚠️", said)
        self.assertIn("A code step. ✅ / ❌ / ⚠️", said)

    def test_a_nested_item_sits_under_its_step(self) -> None:
        content, _ = self.insert([])
        ordered = next(node for node in content if node["type"] == "orderedList")
        self.assertEqual(len(ordered["content"]), 2)
        self.assertIn("bulletList", kinds(ordered["content"][0]))

    def test_a_fenced_block_inside_a_step_stays_code(self) -> None:
        content, _ = self.insert([])
        ordered = next(node for node in content if node["type"] == "orderedList")
        second = ordered["content"][1]
        self.assertIn("codeBlock", kinds(second))
        self.assertIn("./dev down", text_of(second))

    def test_a_second_run_keeps_line_one_as_the_tester_left_it(self) -> None:
        old = [
            paragraph("My notes as tester."),
            paragraph("For environment setup see SCRUM-1050."),
            paragraph("old steps"),
        ]
        content, state = self.insert(old)
        self.assertEqual(state, "updated")
        self.assertEqual(text_of(content[0]), "My notes as tester.")
        self.assertEqual(text_of(content[1]), "For environment setup see SCRUM-1050.")
        self.assertNotIn("old steps", text_of({"content": content}))
        self.assertNotIn("[agent]", text_of({"content": content}))

    def test_a_tester_who_removed_the_agent_line_keeps_the_pointer_first(self) -> None:
        old = [paragraph("For environment setup see SCRUM-1050."), paragraph("old steps")]
        content, state = self.insert(old)
        self.assertEqual(state, "updated")
        self.assertEqual(text_of(content[0]), "For environment setup see SCRUM-1050.")
        self.assertNotIn("[agent]", text_of({"content": content}))

    def test_a_second_run_does_not_add_a_second_pointer(self) -> None:
        first, _ = self.insert([])
        second, state = self.insert(first)
        self.assertEqual(state, "updated")
        pointers = [node for node in second if text_of(node).startswith("For environment setup see ")]
        self.assertEqual(len(pointers), 1)
        self.assertEqual(text_of(second[0]), "[agent]")

    def test_the_real_page_renders_a_section(self) -> None:
        content, _ = post_steps.insert_steps([], MASTER, "SCRUM-892", JIRA)
        said = text_of({"content": content})
        self.assertIn("For environment setup see SCRUM-1050.", said)
        self.assertIn("the planning modal's one column", said)
        self.assertIn("✅ / ❌ / ⚠️", said)

    def test_an_unknown_section_names_the_headings(self) -> None:
        with self.assertRaises(post_steps.Refused) as caught:
            post_steps.insert_steps([], MASTER, "SCRUM-9999", JIRA, post_steps.PAGE)
        self.assertIn("no section matches", str(caught.exception))


class TheText(unittest.TestCase):
    def nodes(self, body: str) -> list[dict]:
        page = temp_page("# Page\n\n## SCRUM-900 — the box\n\n" + body)
        self.addCleanup(page.unlink)
        content, _ = post_steps.insert_steps([], MASTER, "SCRUM-900", JIRA, page)
        return content

    def test_a_wrapped_paragraph_stays_one_paragraph(self) -> None:
        content = self.nodes("**System setup:** one line that\nwraps onto the next.\n")
        paragraphs = [node for node in content if node["type"] == "paragraph"]
        self.assertEqual(len(paragraphs), 4)
        self.assertEqual(text_of(paragraphs[0]), "[agent]")
        self.assertEqual(text_of(paragraphs[1]), "For environment setup see SCRUM-1050.")
        self.assertTrue(text_of(paragraphs[2]).startswith("Steps updated "))
        self.assertEqual(text_of(paragraphs[3]), "System setup: one line that wraps onto the next.")

    def test_bold_across_a_wrap_and_code_inside_bold_keep_their_marks(self) -> None:
        content = self.nodes("1. **`+10 min` is\noff.**\n")
        code = next(node for node in text_nodes({"content": content}) if node["text"] == "+10 min")
        self.assertEqual({mark["type"] for mark in code["marks"]}, {"strong", "code"})
        said = text_of({"content": content})
        self.assertIn("+10 min is off. ✅ / ❌ / ⚠️", said)
        self.assertNotIn("**", said)
        self.assertNotIn("`", said)

    def test_italic_keeps_its_mark_without_the_asterisks(self) -> None:
        content = self.nodes("1. The report says *These findings describe the marks as they were checked*.\n")
        italic = next(
            node
            for node in text_nodes({"content": content})
            if node["text"].startswith("These findings")
        )
        self.assertEqual([mark["type"] for mark in italic["marks"]], ["em"])
        self.assertNotIn("*", text_of({"content": content}))

    def test_an_absolute_link_keeps_its_label_and_href(self) -> None:
        content = self.nodes("1. See [the guide](https://example.com/guide).\n")
        link = next(node for node in text_nodes({"content": content}) if node["text"] == "the guide")
        self.assertEqual(link["marks"], [{"type": "link", "attrs": {"href": "https://example.com/guide"}}])
        self.assertNotIn("](", text_of({"content": content}))

    def test_a_relative_link_becomes_its_label_text(self) -> None:
        content = self.nodes("1. See [notes](notes.md).\n")
        said = text_of({"content": content})
        self.assertIn("See notes.", said)
        self.assertNotIn("notes.md", said)
        self.assertFalse(
            any("marks" in node for node in text_nodes({"content": content}) if node["text"] == "notes")
        )

    def test_the_real_route_check_setup_stays_in_one_paragraph(self) -> None:
        content, _ = post_steps.insert_steps([], MASTER, "SCRUM-1004", JIRA)
        paragraphs = [node for node in content if node["type"] == "paragraph"]
        setup = next(node for node in paragraphs if text_of(node).startswith("System setup:"))
        self.assertIn("./dev data load small-rounding-course", text_of(setup))
        state = next(node for node in paragraphs if text_of(node).startswith("Initial app state:"))
        self.assertIn("Open DevTools on its Network tab.", text_of(state))


class TheRun(unittest.TestCase):
    def setUp(self) -> None:
        self.page = temp_page(PAGE)
        self.addCleanup(self.page.unlink)
        self.calls: list[tuple[str, str, dict | None]] = []

    def send(self, master: dict, key: dict | None = None):
        def call(method: str, url: str, payload: dict | None, env: dict) -> dict:
            self.calls.append((method, url, payload))
            if method == "PUT":
                return {}
            if "/issue/SCRUM-1050" in url:
                return master
            return key if key is not None else description([])

        return call

    def master_with_setup(self) -> dict:
        return description([paragraph("Goal."), heading("Start block — SCRUM-1050"), paragraph("git switch develop")])

    def run_it(self, send, env: dict = ENV, argv: list[str] | None = None) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = post_steps.main(
                argv or ["SCRUM-1050", "SCRUM-900", "SCRUM-1103"], self.page, env, send
            )
        return code, out.getvalue(), err.getvalue()

    def test_a_new_key_description_is_written(self) -> None:
        key = description([paragraph("Steps load when this key's test starts.")])
        code, out, _ = self.run_it(self.send(self.master_with_setup(), key))
        self.assertEqual(code, 0)
        self.assertEqual(out.strip(), "SCRUM-1103 test steps added")
        method, url, payload = self.calls[-1]
        self.assertEqual(method, "PUT")
        self.assertTrue(url.endswith("/rest/api/3/issue/SCRUM-1103"))
        content = payload["fields"]["description"]["content"]
        self.assertEqual(text_of(content[0]), "[agent]")
        self.assertEqual(text_of(content[1]), "For environment setup see SCRUM-1050.")
        self.assertIn("nothing changes ✅ / ❌ / ⚠️", text_of({"content": content}))

    def test_the_master_is_read_for_its_start_block_and_the_key_before_the_write(self) -> None:
        self.run_it(self.send(self.master_with_setup()))
        self.assertEqual([call[0] for call in self.calls], ["GET", "GET", "PUT"])
        self.assertIn("/issue/SCRUM-1050?fields=description", self.calls[0][1])
        self.assertIn("/issue/SCRUM-1103?fields=description", self.calls[1][1])

    def test_a_master_without_a_start_block_stops_it_and_writes_nothing(self) -> None:
        code, _, err = self.run_it(self.send(description([paragraph("Goal.")])))
        self.assertEqual(code, 2)
        self.assertIn("no start block on SCRUM-1050; run ./dev add-startup SCRUM-1050 first", err)
        self.assertEqual([call[0] for call in self.calls], ["GET"])

    def test_a_second_run_updates_the_key_description(self) -> None:
        key = description([paragraph("[agent]"), paragraph("For environment setup see SCRUM-1050.")])
        code, out, _ = self.run_it(self.send(self.master_with_setup(), key))
        self.assertEqual(code, 0)
        self.assertEqual(out.strip(), "SCRUM-1103 test steps updated")

    def test_a_missing_variable_stops_it_and_names_it(self) -> None:
        partial = {"JIRA_DOMAIN": "example", "JIRA_EMAIL": "sailor@example.com"}
        code, _, err = self.run_it(self.send({}), env=partial)
        self.assertEqual(code, 2)
        self.assertIn("JIRA_API_TOKEN", err)
        self.assertEqual(self.calls, [])

    def test_an_unknown_section_stops_it_and_writes_nothing(self) -> None:
        code, _, err = self.run_it(
            self.send(self.master_with_setup()), argv=["SCRUM-1050", "SCRUM-9999", "SCRUM-1103"]
        )
        self.assertEqual(code, 2)
        self.assertIn("no section matches", err)
        self.assertEqual([call[0] for call in self.calls], ["GET", "GET"])

    def test_one_argument_prints_the_usage(self) -> None:
        code, _, err = self.run_it(self.send({}), argv=["SCRUM-1050"])
        self.assertEqual(code, 2)
        self.assertIn("usage:", err)

    def test_the_startup_flag_writes_the_block_to_the_master_description(self) -> None:
        code, out, _ = self.run_it(
            self.send(description([paragraph("Goal.")])), argv=["--startup", "SCRUM-1050"]
        )
        self.assertEqual(code, 0)
        self.assertEqual(out.strip(), "SCRUM-1050 start block added")
        self.assertEqual([call[0] for call in self.calls], ["GET", "PUT"])
        method, url, payload = self.calls[-1]
        self.assertEqual(method, "PUT")
        self.assertTrue(url.endswith("/rest/api/3/issue/SCRUM-1050"))
        content = payload["fields"]["description"]["content"]
        self.assertEqual(text_of(content[0]), "Goal.")
        self.assertEqual(text_of(content[1]), "Start block — SCRUM-1050")
        self.assertIn("git switch develop", text_of({"content": content}))

    def test_a_second_startup_run_updates_only_the_block(self) -> None:
        old = description(
            [
                paragraph("Goal."),
                heading("Start block — SCRUM-1050"),
                paragraph("old setup"),
                heading("Summary"),
                paragraph("1. SCRUM-1103 — ❌"),
            ]
        )
        code, out, _ = self.run_it(self.send(old), argv=["--startup", "SCRUM-1050"])
        self.assertEqual(code, 0)
        self.assertEqual(out.strip(), "SCRUM-1050 start block updated")
        content = self.calls[-1][2]["fields"]["description"]["content"]
        said = text_of({"content": content})
        self.assertNotIn("old setup", said)
        self.assertIn("1. SCRUM-1103 — ❌", said)


class TheSite(unittest.TestCase):
    def test_a_bare_host_is_accepted(self) -> None:
        self.assertEqual(post_steps.site("example.atlassian.net"), "https://example.atlassian.net")

    def test_a_scheme_and_a_trailing_slash_are_stripped(self) -> None:
        self.assertEqual(post_steps.site("https://example.atlassian.net/"), "https://example.atlassian.net")

    def test_a_suffix_is_not_doubled(self) -> None:
        self.assertEqual(post_steps.site("https://example/"), "https://example.atlassian.net")


if __name__ == "__main__":
    unittest.main()
