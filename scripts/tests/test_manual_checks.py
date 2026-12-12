"""The manual-check renderer (SCRUM-870): markers land on criteria, and nowhere else.

A tester copies a section into the ticket they test from and deletes the marker that did not happen,
so a marker in the wrong place is worse than no markers at all. These hold the places it must and
must not go, and that the real page renders through `./dev checks`.
"""

from __future__ import annotations

import contextlib
import io
import re
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import manual_checks  # noqa: E402 - the script is imported once its own directory is on the path

ROOT = Path(__file__).resolve().parents[2]
PAGE = ROOT / "docs" / "manual-checks.md"


class TheChecklist(unittest.TestCase):
    def render(self, *lines: str) -> list[str]:
        return manual_checks.checklist(list(lines))

    def test_a_one_line_criterion_is_marked(self) -> None:
        self.assertEqual(
            self.render("1. **The panel.** It shows.", ""),
            ["1. **The panel.** It shows. ✅ / ❌ / ⚠️", ""],
        )

    def test_a_wrapped_criterion_is_marked_once_at_its_end(self) -> None:
        rendered = self.render("1. **The copy.** The title with the leg,", "   the times and the tables.")
        self.assertEqual(rendered[0], "1. **The copy.** The title with the leg,")
        self.assertEqual(rendered[1], "   the times and the tables. ✅ / ❌ / ⚠️")

    def test_a_lead_in_to_nested_criteria_is_left_alone(self) -> None:
        rendered = self.render("1. **Click a marker.** Expect:", "   - **edit, then Cancel**: nothing changes")
        self.assertEqual(rendered[0], "1. **Click a marker.** Expect:")
        self.assertEqual(rendered[1], "   - **edit, then Cancel**: nothing changes ✅ / ❌ / ⚠️")

    def test_a_wrapped_lead_in_is_left_alone(self) -> None:
        rendered = self.render(
            "2. **Import it again.** Expect the question, and then:",
            "   - **Use the stored course** — the marks stay",
        )
        self.assertEqual(rendered[0], "2. **Import it again.** Expect the question, and then:")
        self.assertEqual(rendered[1], "   - **Use the stored course** — the marks stay ✅ / ❌ / ⚠️")

    def test_a_fenced_code_block_is_not_marked(self) -> None:
        rendered = self.render("1. **Start clean.**", "   ```sh", "   git switch develop", "   ```", "")
        self.assertEqual(rendered[1:4], ["   ```sh", "   git switch develop", "   ```"])
        self.assertEqual(rendered[0], "1. **Start clean.** ✅ / ❌ / ⚠️")

    def test_a_marker_already_there_is_not_doubled(self) -> None:
        self.assertEqual(self.render("- it passed ✅"), ["- it passed ✅"])

    def test_a_warning_already_there_is_not_doubled(self) -> None:
        self.assertEqual(self.render("- it held, with a caveat ⚠️"), ["- it held, with a caveat ⚠️"])

    def test_prose_between_items_is_not_marked(self) -> None:
        rendered = self.render("1. **One.** Done.", "", "What the eyes settle here is the placement.")
        self.assertEqual(rendered[2], "What the eyes settle here is the placement.")

    def test_a_lead_in_before_a_code_block_is_marked(self) -> None:
        rendered = self.render("3. **Restart it:**", "", "   ```sh", "   docker compose restart web-dev", "   ```")
        self.assertEqual(rendered[0], "3. **Restart it:** ✅ / ❌ / ⚠️")


class TheSections(unittest.TestCase):
    def setUp(self) -> None:
        self.found = manual_checks.sections(
            "# Page\n\nIntro.\n\n## SCRUM-830 — the printed plan\n\n1. **Print it.**\n\n"
            "## SCRUM-738 — the chart's conditions\n\n1. **The panel.**\n\n"
            "## The standing pass\n\n1. **Walk the page.**\n"
        )

    def test_every_section_is_found_in_order(self) -> None:
        self.assertEqual(
            [section.title for section in self.found],
            ["SCRUM-830 — the printed plan", "SCRUM-738 — the chart's conditions", "The standing pass"],
        )

    def test_a_heading_is_found_by_a_case_insensitive_substring(self) -> None:
        self.assertEqual(len(manual_checks.select(self.found, ["scrum-830"])), 1)

    def test_a_substring_that_names_two_sections_is_refused(self) -> None:
        with self.assertRaises(LookupError) as caught:
            manual_checks.select(self.found, ["SCRUM"])
        self.assertIn("names 2 sections", str(caught.exception))

    def test_an_unknown_section_lists_what_exists(self) -> None:
        with self.assertRaises(LookupError) as caught:
            manual_checks.select(self.found, ["SCRUM-999"])
        self.assertIn("SCRUM-830 — the printed plan", str(caught.exception))


class TheStartBlock(unittest.TestCase):
    """SCRUM-899: the setup every plan opens with, printed first and never marked."""

    PAGE = (
        "# Page\n\n## Every test plan starts here\n\nCopy it.\n\n```sh\ngit switch develop\n```\n\n"
        "## SCRUM-830 — the printed plan\n\n1. **Print it.**\n"
    )

    def page(self, body: str) -> Path:
        handle = tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8")
        handle.write(body)
        handle.close()
        self.addCleanup(Path(handle.name).unlink)
        return Path(handle.name)

    def printed(self, page: Path, wanted: list[str]) -> str:
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(manual_checks.main(wanted, page), 0)
        return output.getvalue()

    def test_a_plan_opens_with_the_start_block(self) -> None:
        text = self.printed(self.page(self.PAGE), ["SCRUM-830"])
        self.assertTrue(text.startswith("## Every test plan starts here"))
        self.assertLess(text.index("Every test plan"), text.index("SCRUM-830"))
        self.assertIn("git switch develop\n```", text)

    def test_the_start_block_carries_no_marker(self) -> None:
        text = self.printed(self.page(self.PAGE), ["SCRUM-830"])
        block, steps = text.split("## SCRUM-830")
        self.assertNotIn("✅", block)
        self.assertIn("1. **Print it.** ✅ / ❌ / ⚠️", steps)

    def test_the_start_block_asked_for_alone_prints_once(self) -> None:
        text = self.printed(self.page(self.PAGE), ["every test plan"])
        self.assertEqual(text.count("## Every test plan starts here"), 1)

    def test_the_real_page_opens_a_plan_with_it(self) -> None:
        text = self.printed(PAGE, ["SCRUM-830"])
        self.assertTrue(text.startswith("## Every test plan starts here"))
        # One command does what the two lines did, and proves the page serves the checkout (SCRUM-931).
        self.assertIn("./dev reset", text)
        self.assertNotIn("git switch develop && git pull --ff-only", text)
        self.assertIn("http://localhost:5173", text)


class TheCopiedSteps(unittest.TestCase):
    """SCRUM-1019: a step runs from the page alone, and a copy names a section that exists."""

    COPY = re.compile(r"^>>> (?P<title>\S.*)$")
    ELSEWHERE = re.compile(
        r"(?:see|as in|the steps in|copy (?:it |them )?from) SCRUM-\d+",
        re.IGNORECASE,
    )

    def setUp(self) -> None:
        self.text = PAGE.read_text(encoding="utf-8")
        self.found = manual_checks.sections(self.text)

    def test_every_copy_names_a_section_that_exists(self) -> None:
        copies = [match.group("title").strip() for match in map(self.COPY.match, self.text.splitlines()) if match]
        for title in copies:
            self.assertEqual(len(manual_checks.select(self.found, [title])), 1, title)

    def test_no_step_sends_a_reader_to_another_ticket(self) -> None:
        for section in self.found:
            for line in section.body:
                if self.COPY.match(line):
                    continue  # a copy line is followed by the steps themselves
                self.assertIsNone(self.ELSEWHERE.search(line), f"{section.title}: {line.strip()}")

    def test_the_sections_that_needed_a_copy_carry_the_steps(self) -> None:
        # The four steps the 0.2.3 round could not run (SCRUM-976, 973, 969, 972) now stand alone.
        for query, wanted in (
            ("SCRUM-976", "Mainsail, J1, J2"),
            ("SCRUM-973", "Make the old store"),
            ("SCRUM-969", "curl -s http://localhost:8000/v1/tide-stations"),
            ("SCRUM-972", "A pass reads three things"),
        ):
            section = manual_checks.select(self.found, [query])[0]
            self.assertIn(wanted, "\n".join(section.body), query)


class TheCommand(unittest.TestCase):
    def test_the_real_page_renders_a_section_with_markers(self) -> None:
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            completed = manual_checks.main(["SCRUM-830"], PAGE)
        self.assertEqual(completed, 0)
        text = output.getvalue()
        self.assertTrue(text.startswith("## Every test plan starts here"))
        self.assertIn("## SCRUM-830 — the printed plan", text)
        self.assertIn("✅ / ❌ / ⚠️", text)

    def test_the_real_page_marks_no_code_line(self) -> None:
        section = manual_checks.select(manual_checks.sections(PAGE.read_text(encoding="utf-8")), [
            "Am I testing this commit?"
        ])[0]
        rendered = "\n".join(manual_checks.checklist(section.body))
        self.assertIn("git switch <branch-under-test>", rendered)
        for line in rendered.splitlines():
            if "git switch <branch-under-test>" in line:
                self.assertNotIn("✅", line)

    def test_the_page_renders_every_criterion_with_one_marker(self) -> None:
        section = manual_checks.select(manual_checks.sections(PAGE.read_text(encoding="utf-8")), [
            "SCRUM-738"
        ])[0]
        rendered = "\n".join(manual_checks.checklist(section.body))
        self.assertGreaterEqual(rendered.count("✅ / ❌ / ⚠️"), 5)

    def test_no_arguments_prints_the_usage(self) -> None:
        error = io.StringIO()
        with contextlib.redirect_stderr(error):
            self.assertEqual(manual_checks.main([], PAGE), 2)
        self.assertIn("usage:", error.getvalue())

    def test_list_names_the_sections(self) -> None:
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(manual_checks.main(["--list"], PAGE), 0)
        self.assertIn("SCRUM-830 — the printed plan", output.getvalue())

    def test_dev_dispatches_checks(self) -> None:
        dev = (ROOT / "dev").read_text(encoding="utf-8")
        self.assertIn("checks)", dev)
        self.assertIn("scripts/manual_checks.py", dev)


if __name__ == "__main__":
    unittest.main()
