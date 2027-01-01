"""The manual-check renderer (SCRUM-870): markers land on criteria, and nowhere else.

A tester copies a section into the ticket they test from and deletes the marker that did not happen,
so a marker in the wrong place is worse than no markers at all. These hold the places it must and
must not go, and that the real page renders through `./dev checks`.
"""

from __future__ import annotations

import contextlib
import io
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import manual_checks  # noqa: E402 - the script is imported once its own directory is on the path
import round as manual_round  # noqa: E402 - a round is printed by the page's own reader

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

    def test_no_two_commands_are_joined_with_then(self) -> None:
        text = PAGE.read_text(encoding="utf-8")
        command = r"`(?:\./dev|git|docker|curl|uv|npm|python3?)[^`]*`"
        chained = re.compile(command + r",\s*then\s+" + command)
        self.assertIsNone(chained.search(text))
        self.assertIn("./dev down -v; ./dev reset; ./dev version", text)

    def test_the_real_page_keeps_the_writing_rules_out_of_a_plan(self) -> None:
        text = self.printed(PAGE, ["SCRUM-830"])
        self.assertNotIn("How a test section is written", text)
        self.assertNotIn("**One app state.**", text)

    def test_the_start_block_leaves_the_how_to_to_its_page(self) -> None:
        text = self.printed(PAGE, ["SCRUM-830"])
        start = text.split("## SCRUM-830", 1)[0]
        self.assertIn("manual-test-howto.md", start)
        self.assertNotIn("**How a section reads.**", start)
        self.assertNotIn("**Mark each step and report a finding.**", start)

    def test_the_how_to_page_holds_the_reading_and_marking_rules(self) -> None:
        howto = (ROOT / "docs" / "manual-test-howto.md").read_text(encoding="utf-8")
        self.assertIn("## How a section reads", howto)
        self.assertIn("## Mark each step and report a finding", howto)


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


class TheKeys(unittest.TestCase):
    """SCRUM-1089: one heading names every key a round lists, and every key a set serves."""

    def setUp(self) -> None:
        self.found = manual_checks.sections(PAGE.read_text(encoding="utf-8"))
        manifest = json.loads((ROOT / "fixtures" / "data" / "manifest.json").read_text(encoding="utf-8"))
        self.served = [key for entry in manifest["sets"] for key in entry["tickets"]]
        self.pool = [
            item["key"]
            for entry in manual_round.rounds()
            for item in manual_round.items(entry)
        ]

    def test_every_key_a_set_serves_has_a_heading(self) -> None:
        self.assertEqual(manual_checks.untitled(self.served, self.found), [])

    def test_every_key_the_round_lists_has_a_heading(self) -> None:
        self.assertEqual(manual_checks.untitled(self.pool, self.found), [])

    def test_no_key_is_named_by_two_headings(self) -> None:
        self.assertEqual(manual_checks.doubled(self.found), [])

    def test_a_key_with_no_heading_is_named(self) -> None:
        without = [section for section in self.found if "SCRUM-1012" not in section.title]
        self.assertEqual(manual_checks.untitled(["SCRUM-1012"], without), ["SCRUM-1012"])

    def test_a_key_with_two_headings_is_named(self) -> None:
        found = manual_checks.sections("## SCRUM-1 — one\n\n1. **A.**\n\n## SCRUM-1 — two\n\n1. **B.**\n")
        self.assertIn("SCRUM-1 is named by 2 headings", manual_checks.doubled(found)[0])

    def test_the_round_file_holds_each_pool_in_order(self) -> None:
        pools = {
            entry["key"]: [item["key"] for item in manual_round.items(entry)]
            for entry in manual_round.rounds()
        }
        self.assertEqual(pools["SCRUM-1088"][0], "SCRUM-1012")
        self.assertEqual(pools["SCRUM-1088"][-1], "SCRUM-1020")
        self.assertEqual(len(pools["SCRUM-1088"]), 20)
        self.assertEqual(pools["SCRUM-1247"][0], "SCRUM-996")
        self.assertEqual(len(pools["SCRUM-1247"]), 19)
        for keys in pools.values():
            self.assertEqual(len(keys), len(set(keys)))


class TheRoundCommand(unittest.TestCase):
    """SCRUM-1089: ./dev round prints the pool in run order, and names a key with no section."""

    def setUp(self) -> None:
        self.found = manual_checks.sections(PAGE.read_text(encoding="utf-8"))

    def run_round(self, argv: list[str], page: Path = PAGE, pool: Path = manual_round.POOL):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = manual_round.main(argv, page, pool)
        return code, out.getvalue(), err.getvalue()

    def temporary(self, body: str, suffix: str) -> Path:
        handle = tempfile.NamedTemporaryFile("w", suffix=suffix, delete=False, encoding="utf-8")
        handle.write(body)
        handle.close()
        self.addCleanup(Path(handle.name).unlink)
        return Path(handle.name)

    def test_the_round_prints_its_keys_in_order(self) -> None:
        code, out, _ = self.run_round(["SCRUM-1088"])
        self.assertEqual(code, 0)
        entry = next(entry for entry in manual_round.rounds() if entry["key"] == "SCRUM-1088")
        keys = [item["key"] for item in manual_round.items(entry)]
        places = [out.index(key) for key in keys]
        self.assertEqual(places, sorted(places))
        self.assertIn("System setup: ", out)
        self.assertIn("Initial app state: ", out)

    def test_the_whole_pool_has_one_section_each(self) -> None:
        for entry in manual_round.rounds():
            self.assertEqual(manual_round.problems(entry, self.found), [])

    def test_a_key_with_no_heading_is_named(self) -> None:
        page = self.temporary(
            "## SCRUM-1 — a section\n\n**System setup:** `a set`: `./dev data load a`.\n\n"
            "**Initial app state:** none — the run page.\n\n1. **A.**\n",
            ".md",
        )
        pool = self.temporary(
            '{"rounds": [{"key": "SCRUM-9", "title": "A round", "groups": '
            '[{"name": "Round 1", "items": [{"key": "SCRUM-9", "priority": "High"}]}]}]}',
            ".json",
        )
        code, out, err = self.run_round(["SCRUM-9"], page, pool)
        self.assertEqual(code, 1)
        self.assertIn("SCRUM-9 has no single heading", err)
        self.assertIn("no heading names this key", out)

    def test_a_round_the_file_does_not_hold_is_refused(self) -> None:
        code, _, err = self.run_round(["SCRUM-9999"])
        self.assertEqual(code, 2)
        self.assertIn("usage:", err)

    def test_a_key_in_lower_or_mixed_case_prints_the_same_round(self) -> None:
        """SCRUM-1108: a key arrives in whatever case it was typed, and finds its round."""
        upper = self.run_round(["SCRUM-1088"])
        self.assertEqual(upper[0], 0)
        self.assertEqual(self.run_round(["scrum-1088"]), upper)
        self.assertEqual(self.run_round(["Scrum-1088"]), upper)

    def test_a_lower_case_key_that_names_no_round_is_refused(self) -> None:
        code, _, err = self.run_round(["scrum-9999"])
        self.assertEqual(code, 2)
        self.assertIn("usage:", err)

    def test_no_round_prints_every_key_with_its_section(self) -> None:
        code, out, _ = self.run_round([])
        self.assertEqual(code, 0)
        self.assertIn("SCRUM-1012", out)
        self.assertIn("Highest", out)

    def test_dev_dispatches_round(self) -> None:
        dev = (ROOT / "dev").read_text(encoding="utf-8")
        self.assertIn("round)", dev)
        self.assertIn("scripts/round.py", dev)


class TheGoal(unittest.TestCase):
    """SCRUM-1164: every check opens with one Goal line saying what it proves."""

    def setUp(self) -> None:
        self.found = manual_checks.sections(PAGE.read_text(encoding="utf-8"))

    def test_every_check_has_its_one_goal_line(self) -> None:
        self.assertEqual(manual_checks.goalless(self.found), [])

    def test_the_prose_sections_carry_no_goal_line(self) -> None:
        for section in self.found:
            if section.title.startswith(manual_checks.NOT_A_CHECK):
                self.assertFalse(any(line.startswith(manual_checks.GOAL) for line in section.body), section.title)

    def test_a_section_without_a_goal_is_named(self) -> None:
        found = manual_checks.sections(
            "## SCRUM-1 — one\n\n**System setup:** `a set`: `./dev data load a`.\n\n"
            "**Initial app state:** none — the run page.\n\n1. **A.**\n"
        )
        self.assertIn("no Goal line", manual_checks.goalless(found)[0])

    def test_a_section_with_empty_goal_text_is_named(self) -> None:
        found = manual_checks.sections("## SCRUM-1 — one\n\n**Goal:**\n\n1. **A.**\n")
        self.assertIn("no Goal text", manual_checks.goalless(found)[0])

    def test_a_goal_line_not_first_is_named(self) -> None:
        found = manual_checks.sections(
            "## SCRUM-1 — one\n\n**System setup:** `a set`.\n\n**Goal:** Show it.\n\n1. **A.**\n"
        )
        self.assertIn("the Goal line is not first", manual_checks.goalless(found)[0])

    def test_two_goal_lines_are_named(self) -> None:
        found = manual_checks.sections("## SCRUM-1 — one\n\n**Goal:** One.\n\n**Goal:** Two.\n\n1. **A.**\n")
        self.assertIn("2 Goal lines", manual_checks.goalless(found)[0])

    def test_the_goal_line_prints_with_the_section_and_carries_no_marker(self) -> None:
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(manual_checks.main(["SCRUM-830"], PAGE), 0)
        goal = next(line for line in output.getvalue().splitlines() if line.startswith("**Goal:**"))
        self.assertNotIn("✅", goal)
        self.assertLess(output.getvalue().index("**Goal:**"), output.getvalue().index("**System setup:**"))


class TheSetupAndState(unittest.TestCase):
    """SCRUM-1090, SCRUM-1192: every check names the setup and the page state to start on."""

    PAGE_ONE = (
        "## SCRUM-1 — one\n\n**System setup:** `a set`: `./dev data load a`.\n\n"
        "**Initial app state:** none — the run page.\n\n1. **A.**\n"
    )

    def setUp(self) -> None:
        self.found = manual_checks.sections(PAGE.read_text(encoding="utf-8"))
        manifest = json.loads((ROOT / "fixtures" / "data" / "manifest.json").read_text(encoding="utf-8"))
        self.sets = [entry["label"] for entry in manifest["sets"]]
        self.ids = [entry["id"] for entry in manifest["sets"]]

    def test_every_check_has_its_two_lines(self) -> None:
        self.assertEqual(manual_checks.untagged(self.found), [])

    def test_the_writing_rules_are_not_a_check(self) -> None:
        titles = [section.title for section in manual_checks.checks(self.found)]
        self.assertNotIn("How a test section is written", titles)

    def test_the_page_states_the_one_app_state_rule(self) -> None:
        self.assertIn("**One app state.**", PAGE.read_text(encoding="utf-8"))

    def test_the_page_states_the_name_both_areas_rule(self) -> None:
        self.assertIn("**Name both areas.**", PAGE.read_text(encoding="utf-8"))

    def test_the_page_states_the_network_tab_rule(self) -> None:
        self.assertIn("**Open the Network tab before step 1.**", PAGE.read_text(encoding="utf-8"))

    def test_the_page_states_the_devtools_clicks_rule(self) -> None:
        # SCRUM-1196: the reader does not have to know DevTools.
        page = PAGE.read_text(encoding="utf-8")
        self.assertIn("**Say which DevTools click.**", page)
        rule = page.split("**Say which DevTools click.**", 1)[1].split("\n\n", 1)[0]
        self.assertIn("SCRUM-1196", rule)
        self.assertIn("Fetch/XHR", rule)
        self.assertIn("Payload", rule)

    def test_saved_plan_steps_name_the_saved_plans_card_and_plan_name(self) -> None:
        # SCRUM-1196: "Under the schedule" did not say where the name field is.
        for query in ("SCRUM-993", "SCRUM-839", "SCRUM-999"):
            body = "\n".join(manual_checks.select(self.found, [query])[0].body)
            self.assertIn("**Saved plans** card", body, query)
            self.assertIn("**Plan name**", body, query)
            self.assertIn("**Payload**", body, query)
            self.assertNotIn("Under the schedule, type", body, query)

    def test_route_check_steps_do_not_say_the_panel_counts(self) -> None:
        # SCRUM-1196: the panel shows a verdict and findings, not a count.
        for query in ("SCRUM-993", "SCRUM-659", "SCRUM-1004"):
            body = "\n".join(manual_checks.select(self.found, [query])[0].body)
            self.assertNotIn("panel counts what came back", body, query)

    def test_the_clean_course_check_names_the_verdict(self) -> None:
        body = "\n".join(manual_checks.select(self.found, ["SCRUM-993"])[0].body)
        self.assertIn("No blocking findings and no warnings.", body)

    def test_every_check_that_reads_the_network_tab_opens_it_in_initial_state(self) -> None:
        self.assertEqual(manual_checks.network_tabs(self.found), [])

    def network_page(self, initial: str) -> list[manual_checks.Section]:
        return manual_checks.sections(
            "## SCRUM-1 — one\n\n**System setup:** `a set`: `./dev data load a`.\n\n"
            f"**Initial app state:** {initial}\n\n1. **Check.** The network tab shows one call.\n"
        )

    def test_a_check_that_reads_the_network_tab_needs_it_in_initial_state(self) -> None:
        found = self.network_page("none — the run page.")
        self.assertIn("Network tab is read", manual_checks.network_tabs(found)[0])

    def test_a_check_that_opens_the_network_tab_in_initial_state_passes(self) -> None:
        found = self.network_page("Open the run page on 5173. Open DevTools on its **Network** tab.")
        self.assertEqual(manual_checks.network_tabs(found), [])

    def test_the_hour_step_names_the_readout_and_the_time_bar(self) -> None:
        # SCRUM-1194: the action is in the time bar and the start hour is checked in the readout.
        for query in ("SCRUM-738", "SCRUM-1018"):
            section = manual_checks.select(self.found, [query])[0]
            body = "\n".join(section.body)
            hour = body.split("2. **The hour.**", 1)[1].split("3.", 1)[0]
            self.assertIn("readout panel", hour)
            self.assertIn("time bar", hour)

    def test_no_check_uses_the_old_start_or_data_lines(self) -> None:
        for section in manual_checks.checks(self.found):
            for line in section.body:
                self.assertFalse(line.startswith("**Start:**"), section.title)
                self.assertFalse(line.startswith("**Data:**"), section.title)

    def test_every_setup_line_names_one_set(self) -> None:
        for title, label in manual_checks.labels(self.found):
            if label:
                self.assertIn(label, self.sets, title)

    def test_every_data_load_names_a_manifest_set(self) -> None:
        # SCRUM-1076: a step loads its own data, so every load id is checked against the manifest.
        page = PAGE.read_text(encoding="utf-8")
        loads = re.findall(r"`\./dev data load ([^`;]+)", page)
        self.assertTrue(loads)
        for name in loads:
            name = name.strip()
            if name.startswith("<"):
                continue  # the placeholder in the writing rules
            self.assertIn(name, self.ids, name)

    def test_every_set_id_named_in_a_section_exists_in_the_manifest(self) -> None:
        # SCRUM-1372: no manual step names data that no manifest set serves.
        self.assertEqual(manual_checks.missing_loads(self.found, self.ids), [])

    def test_an_unknown_set_id_in_a_section_is_named(self) -> None:
        found = manual_checks.sections(
            "## SCRUM-1 — one\n\n**Goal:** One.\n\n**System setup:** `a set`: `./dev data load ghost-set`.\n\n"
            "**Initial app state:** none — the run page.\n\n1. **A.** Run `./dev data load ghost-set`.\n"
        )
        said = manual_checks.missing_loads(found, self.ids)
        self.assertEqual(len(said), 1)
        self.assertIn("ghost-set is not a set in the manifest", said[0])

    def test_the_page_states_the_two_setup_blocks_rule(self) -> None:
        # SCRUM-1076: the stack sits in System setup, the set the section uses sits in Data.
        page = PAGE.read_text(encoding="utf-8")
        self.assertIn("**Two blocks in a setup: stack, then data.**", page)
        rule = page.split("**Two blocks in a setup: stack, then data.**", 1)[1].split("\n\n", 1)[0]
        self.assertIn("**Data for load**", rule)
        self.assertIn("runs its own `./dev data load <id>`", rule)
        self.assertIn("SCRUM-1076", rule)

    def test_no_setup_line_names_a_path(self) -> None:
        self.assertEqual(manual_checks.paths(self.found), [])

    def test_a_section_without_setup_is_named(self) -> None:
        found = manual_checks.sections(
            "## SCRUM-1 — one\n\n**Initial app state:** none — the run page.\n\n1. **A.**\n"
        )
        self.assertIn("no System setup line", manual_checks.untagged(found)[0])

    def test_a_section_without_state_is_named(self) -> None:
        found = manual_checks.sections(
            "## SCRUM-1 — one\n\n**System setup:** `a set`: `./dev data load a`.\n"
        )
        self.assertIn("no Initial app state line", manual_checks.untagged(found)[0])

    def test_a_section_with_empty_state_text_is_named(self) -> None:
        found = manual_checks.sections(
            "## SCRUM-1 — one\n\n**System setup:** `a set`: `./dev data load a`.\n\n"
            "**Initial app state:**\n"
        )
        self.assertIn("no Initial app state text", manual_checks.untagged(found)[0])

    def test_a_setup_line_with_a_path_is_named(self) -> None:
        found = manual_checks.sections(
            "## SCRUM-1 — one\n\n**System setup:** `a set`: choose apps/web/x.gpx\n\n"
            "**Initial app state:** none.\n"
        )
        self.assertIn("apps/web/x.gpx", manual_checks.paths(found)[0])

    def test_the_dev_command_is_not_a_path(self) -> None:
        found = manual_checks.sections(self.PAGE_ONE)
        self.assertEqual(manual_checks.paths(found), [])

    def test_every_check_starts_with_the_version_check(self) -> None:
        for section in manual_checks.checks(self.found):
            setup: list[str] = []
            for line in section.body:
                if setup:
                    if not line.strip():
                        break
                    setup.append(line)
                elif line.startswith("**System setup:**"):
                    setup.append(line)
            text = " ".join(setup)
            self.assertIn("./dev version", text, section.title)
            self.assertIn("stop test", text, section.title)
            self.assertIn("triage", text, section.title)

    def test_the_start_block_stops_on_a_version_mismatch(self) -> None:
        section = next(s for s in self.found if s.title.startswith("Every test plan starts here"))
        text = "\n".join(section.body)
        self.assertIn("./dev version", text)
        self.assertIn("stop test", text)
        self.assertIn("triage", text)

    def test_the_round_prints_both_blocks_for_every_key(self) -> None:
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(manual_round.main(["SCRUM-1088"], PAGE), 0)
        printed = out.getvalue()
        self.assertEqual(printed.count("   System setup: "), 20)
        self.assertEqual(printed.count("   Initial app state: "), 20)


if __name__ == "__main__":
    unittest.main()
