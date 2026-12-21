"""The helper that puts a section on the round ticket (SCRUM-1052, SCRUM-1273).

The comment is the tester's worksheet, so the tests hold the places it must keep: the marker line a
second run finds, the pointer line linked to the round's start block comment, one node per step, the
start block on its own comment and unmarked, and code blocks that stay code. No test reaches Jira: the
request is one function, and each case passes its own.
"""

from __future__ import annotations

import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import post_steps  # noqa: E402 - the script is imported once its own directory is on the path

ENV = {"JIRA_DOMAIN": "example", "JIRA_EMAIL": "sailor@example.com", "JIRA_API_TOKEN": "token"}
STARTUP = ("SCRUM-1050", "12320", "https://example.atlassian.net")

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


class TheKeys(unittest.TestCase):
    def test_the_round_id_and_key_in_any_case_are_upper_case(self) -> None:
        self.assertEqual(
            post_steps.keys(["scrum-1050", "12320", "Scrum-892"]),
            ("SCRUM-1050", "12320", "SCRUM-892"),
        )

    def test_two_keys_are_refused_with_the_usage(self) -> None:
        with self.assertRaises(post_steps.Refused) as caught:
            post_steps.keys(["SCRUM-1050", "SCRUM-892"])
        self.assertIn("usage:", str(caught.exception))

    def test_a_word_that_is_not_a_key_is_refused(self) -> None:
        with self.assertRaises(post_steps.Refused) as caught:
            post_steps.keys(["SCRUM-1050", "12320", "892"])
        self.assertIn("'892' is not a ticket key", str(caught.exception))

    def test_a_word_that_is_not_a_comment_id_is_refused(self) -> None:
        with self.assertRaises(post_steps.Refused) as caught:
            post_steps.keys(["SCRUM-1050", "start", "SCRUM-892"])
        self.assertIn("'start' is not a comment id", str(caught.exception))


class TheStartBlock(unittest.TestCase):
    """The block that is setup, not a criterion, and goes on the round once (SCRUM-1070)."""

    def setUp(self) -> None:
        self.page = temp_page(PAGE)
        self.addCleanup(self.page.unlink)

    def test_one_key_names_the_round_and_no_section(self) -> None:
        self.assertEqual(post_steps.setup_key(["scrum-1050"]), "SCRUM-1050")

    def test_a_second_key_is_refused(self) -> None:
        with self.assertRaises(post_steps.Refused) as caught:
            post_steps.setup_key(["SCRUM-1050", "SCRUM-900"])
        self.assertIn("usage:", str(caught.exception))

    def test_a_word_that_is_not_a_key_is_refused(self) -> None:
        with self.assertRaises(post_steps.Refused) as caught:
            post_steps.setup_key(["1050"])
        self.assertIn("'1050' is not a ticket key", str(caught.exception))

    def test_it_opens_with_its_own_marker(self) -> None:
        body = post_steps.setup_comment("SCRUM-1050", self.page)
        self.assertEqual(text_of(body["content"][0]), "Start block — SCRUM-1050")

    def test_it_carries_the_block_with_no_marker(self) -> None:
        said = text_of(post_steps.setup_comment("SCRUM-1050", self.page))
        self.assertIn("git switch develop", said)
        self.assertNotIn("✅", said)


class TheComment(unittest.TestCase):
    def setUp(self) -> None:
        self.page = temp_page(PAGE)
        self.addCleanup(self.page.unlink)
        self.body = post_steps.comment("SCRUM-900", STARTUP, self.page)

    def test_the_comment_opens_with_its_marker(self) -> None:
        first = self.body["content"][0]
        self.assertEqual(first["type"], "heading")
        self.assertEqual(text_of(first), "Test plan — SCRUM-900")

    def test_the_comment_points_linked_to_the_start_block(self) -> None:
        second = self.body["content"][1]
        self.assertEqual(second["type"], "paragraph")
        self.assertEqual(text_of(second), "Shared setup and rules: Start block — SCRUM-1050.")
        link = next(node for node in text_nodes(second) if node.get("text") == "Start block — SCRUM-1050")
        self.assertEqual(
            link["marks"],
            [
                {
                    "type": "link",
                    "attrs": {
                        "href": "https://example.atlassian.net/browse/SCRUM-1050?focusedCommentId=12320"
                    },
                }
            ],
        )

    def test_the_steps_comment_carries_no_start_block(self) -> None:
        # A round ticket holds the block once, not once per section (SCRUM-1070).
        self.assertNotIn("git switch develop", text_of(self.body))
        self.assertNotIn("Every test plan starts here", text_of(self.body))

    def test_every_criterion_carries_the_three_markers(self) -> None:
        said = text_of(self.body)
        self.assertIn("nothing changes ✅ / ❌ / ⚠️", said)
        self.assertIn("A code step. ✅ / ❌ / ⚠️", said)

    def test_a_nested_item_sits_under_its_step(self) -> None:
        ordered = next(node for node in self.body["content"] if node["type"] == "orderedList")
        self.assertEqual(len(ordered["content"]), 2)
        self.assertIn("bulletList", kinds(ordered["content"][0]))

    def test_a_fenced_block_inside_a_step_stays_code(self) -> None:
        ordered = next(node for node in self.body["content"] if node["type"] == "orderedList")
        second = ordered["content"][1]
        self.assertIn("codeBlock", kinds(second))
        self.assertIn("./dev down", text_of(second))

    def test_the_real_page_renders_a_section(self) -> None:
        body = post_steps.comment("SCRUM-892", STARTUP)
        said = text_of(body)
        self.assertIn("Shared setup and rules: Start block — SCRUM-1050.", said)
        self.assertIn("the planning modal's one column", said)
        self.assertIn("✅ / ❌ / ⚠️", said)

    def test_an_unknown_section_names_the_headings(self) -> None:
        with self.assertRaises(post_steps.Refused) as caught:
            post_steps.comment("SCRUM-9999", STARTUP, post_steps.PAGE)
        self.assertIn("no section matches", str(caught.exception))


class TheText(unittest.TestCase):
    def comment(self, body: str) -> dict:
        page = temp_page("# Page\n\n## SCRUM-900 — the box\n\n" + body)
        self.addCleanup(page.unlink)
        return post_steps.comment("SCRUM-900", STARTUP, page)

    def test_a_wrapped_paragraph_stays_one_paragraph(self) -> None:
        body = self.comment("**System setup:** one line that\nwraps onto the next.\n")
        paragraphs = [node for node in body["content"] if node["type"] == "paragraph"]
        self.assertEqual(len(paragraphs), 2)
        self.assertEqual(text_of(paragraphs[0]), "Shared setup and rules: Start block — SCRUM-1050.")
        self.assertEqual(text_of(paragraphs[1]), "System setup: one line that wraps onto the next.")

    def test_bold_across_a_wrap_and_code_inside_bold_keep_their_marks(self) -> None:
        body = self.comment("1. **`+10 min` is\noff.**\n")
        code = next(node for node in text_nodes(body) if node["text"] == "+10 min")
        self.assertEqual({mark["type"] for mark in code["marks"]}, {"strong", "code"})
        said = text_of(body)
        self.assertIn("+10 min is off. ✅ / ❌ / ⚠️", said)
        self.assertNotIn("**", said)
        self.assertNotIn("`", said)

    def test_italic_keeps_its_mark_without_the_asterisks(self) -> None:
        body = self.comment("1. The report says *These findings describe the marks as they were checked*.\n")
        italic = next(node for node in text_nodes(body) if node["text"].startswith("These findings"))
        self.assertEqual([mark["type"] for mark in italic["marks"]], ["em"])
        self.assertNotIn("*", text_of(body))

    def test_an_absolute_link_keeps_its_label_and_href(self) -> None:
        body = self.comment("1. See [the guide](https://example.com/guide).\n")
        link = next(node for node in text_nodes(body) if node["text"] == "the guide")
        self.assertEqual(link["marks"], [{"type": "link", "attrs": {"href": "https://example.com/guide"}}])
        self.assertNotIn("](", text_of(body))

    def test_a_relative_link_becomes_its_label_text(self) -> None:
        body = self.comment("1. See [notes](notes.md).\n")
        said = text_of(body)
        self.assertIn("See notes.", said)
        self.assertNotIn("notes.md", said)
        self.assertFalse(any("marks" in node for node in text_nodes(body) if node["text"] == "notes"))

    def test_the_real_route_check_setup_stays_in_one_paragraph(self) -> None:
        body = post_steps.comment("SCRUM-1004", STARTUP)
        paragraphs = [node for node in body["content"] if node["type"] == "paragraph"]
        setup = next(node for node in paragraphs if text_of(node).startswith("System setup:"))
        self.assertIn("./dev data load small-rounding-course", text_of(setup))
        state = next(node for node in paragraphs if text_of(node).startswith("Initial app state:"))
        self.assertIn("Open DevTools on its Network tab.", text_of(state))


class TheEarlierComment(unittest.TestCase):
    def test_the_marker_finds_its_own_comment(self) -> None:
        answer = {
            "comments": [
                {"id": "1", "body": {"content": [{"type": "paragraph", "content": [{"text": "hello"}]}]}},
                {
                    "id": "42",
                    "body": {"content": [{"type": "heading", "content": [{"text": "Test plan — SCRUM-900"}]}]},
                },
            ]
        }
        self.assertEqual(post_steps.identify(answer, "Test plan — SCRUM-900"), "42")

    def test_a_round_without_the_marker_has_none(self) -> None:
        self.assertIsNone(post_steps.identify({"comments": []}, "Test plan — SCRUM-900"))

    def test_a_body_that_is_text_is_skipped(self) -> None:
        answer = {"comments": [{"id": "7", "body": "Test plan — SCRUM-900"}]}
        self.assertIsNone(post_steps.identify(answer, "Test plan — SCRUM-900"))


def block_answer(comment_id: str = "12320") -> dict:
    """Return the round's comments with its start block comment, so the section post can be checked."""
    return {
        "comments": [
            {
                "id": comment_id,
                "body": {
                    "content": [{"type": "heading", "content": [{"text": "Start block — SCRUM-1050"}]}]
                },
            }
        ]
    }


class TheRun(unittest.TestCase):
    def setUp(self) -> None:
        self.page = temp_page(PAGE)
        self.addCleanup(self.page.unlink)
        self.calls: list[tuple[str, str, dict | None]] = []

    def send(self, answer: dict, posted: dict | None = None):
        def call(method: str, url: str, payload: dict | None, env: dict) -> dict:
            self.calls.append((method, url, payload))
            return posted if method == "POST" and posted is not None else answer

        return call

    def run_it(self, send, env: dict = ENV, argv: list[str] | None = None) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = post_steps.main(argv or ["SCRUM-1050", "12320", "SCRUM-900"], self.page, env, send)
        return code, out.getvalue(), err.getvalue()

    def test_a_new_section_is_added_as_one_comment(self) -> None:
        code, out, _ = self.run_it(self.send(block_answer(), posted={"id": "12169"}))
        self.assertEqual(code, 0)
        self.assertEqual(out.strip(), "SCRUM-900 test steps added (comment 12169)")
        method, url, payload = self.calls[-1]
        self.assertEqual(method, "POST")
        self.assertTrue(url.endswith("/rest/api/3/issue/SCRUM-1050/comment"))
        self.assertEqual(text_of(payload["body"]["content"][0]), "Test plan — SCRUM-900")
        self.assertEqual(
            text_of(payload["body"]["content"][1]),
            "Shared setup and rules: Start block — SCRUM-1050.",
        )

    def test_the_comment_is_looked_up_before_it_is_posted(self) -> None:
        self.run_it(self.send(block_answer()))
        self.assertEqual(self.calls[0][0], "GET")
        self.assertIn("/issue/SCRUM-1050/comment?maxResults=100", self.calls[0][1])

    def test_a_second_run_updates_the_comment_it_posted(self) -> None:
        answer = block_answer()
        answer["comments"].append(
            {
                "id": "42",
                "body": {"content": [{"type": "heading", "content": [{"text": "Test plan — SCRUM-900"}]}]},
            }
        )
        code, out, _ = self.run_it(self.send(answer))
        self.assertEqual(code, 0)
        self.assertEqual(out.strip(), "SCRUM-900 test steps updated (comment 42)")
        self.assertEqual(self.calls[1][0], "PUT")
        self.assertTrue(self.calls[1][1].endswith("/comment/42"))

    def test_a_post_answer_without_an_id_keeps_the_old_line(self) -> None:
        code, out, _ = self.run_it(self.send(block_answer()))
        self.assertEqual(code, 0)
        self.assertEqual(out.strip(), "SCRUM-900 test steps added")

    def test_a_missing_variable_stops_it_and_names_it(self) -> None:
        partial = {"JIRA_DOMAIN": "example", "JIRA_EMAIL": "sailor@example.com"}
        code, _, err = self.run_it(self.send({}), env=partial)
        self.assertEqual(code, 2)
        self.assertIn("JIRA_API_TOKEN", err)
        self.assertEqual(self.calls, [])

    def test_an_unknown_section_stops_it(self) -> None:
        code, _, err = self.run_it(self.send(block_answer()), argv=["SCRUM-1050", "12320", "SCRUM-9999"])
        self.assertEqual(code, 2)
        self.assertIn("no section matches", err)

    def test_one_key_prints_the_usage(self) -> None:
        code, _, err = self.run_it(self.send({}), argv=["SCRUM-1050"])
        self.assertEqual(code, 2)
        self.assertIn("usage:", err)

    def test_a_wrong_start_block_id_stops_it_and_posts_nothing(self) -> None:
        code, _, err = self.run_it(self.send(block_answer()), argv=["SCRUM-1050", "999", "SCRUM-900"])
        self.assertEqual(code, 2)
        self.assertIn("comment 999 is not the start block on SCRUM-1050; it is comment 12320", err)
        self.assertEqual([call[0] for call in self.calls], ["GET"])

    def test_a_round_without_a_start_block_stops_it(self) -> None:
        code, _, err = self.run_it(self.send({"comments": []}))
        self.assertEqual(code, 2)
        self.assertIn("no start block on SCRUM-1050; run ./dev add-startup SCRUM-1050 first", err)
        self.assertEqual([call[0] for call in self.calls], ["GET"])

    def test_the_startup_flag_adds_the_block_to_the_round(self) -> None:
        code, out, _ = self.run_it(self.send({"id": "12320"}), argv=["--startup", "SCRUM-1050"])
        self.assertEqual(code, 0)
        self.assertEqual(out.strip(), "SCRUM-1050 start block added (comment 12320)")
        method, url, payload = self.calls[-1]
        self.assertEqual(method, "POST")
        self.assertTrue(url.endswith("/rest/api/3/issue/SCRUM-1050/comment"))
        self.assertEqual(text_of(payload["body"]["content"][0]), "Start block — SCRUM-1050")

    def test_a_second_startup_run_updates_its_own_comment(self) -> None:
        answer = {
            "comments": [
                {
                    "id": "9",
                    "body": {"content": [{"type": "heading", "content": [{"text": "Start block — SCRUM-1050"}]}]},
                }
            ]
        }
        code, out, _ = self.run_it(self.send(answer), argv=["--startup", "SCRUM-1050"])
        self.assertEqual(code, 0)
        self.assertEqual(out.strip(), "SCRUM-1050 start block updated (comment 9)")
        self.assertEqual(self.calls[1][0], "PUT")
        self.assertTrue(self.calls[1][1].endswith("/comment/9"))


class TheSite(unittest.TestCase):
    def test_a_bare_host_is_accepted(self) -> None:
        self.assertEqual(post_steps.site("example.atlassian.net"), "https://example.atlassian.net")

    def test_a_scheme_and_a_trailing_slash_are_stripped(self) -> None:
        self.assertEqual(post_steps.site("https://example.atlassian.net/"), "https://example.atlassian.net")

    def test_a_suffix_is_not_doubled(self) -> None:
        self.assertEqual(post_steps.site("https://example/"), "https://example.atlassian.net")


if __name__ == "__main__":
    unittest.main()
