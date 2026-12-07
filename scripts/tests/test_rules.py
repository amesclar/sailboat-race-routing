"""The rule generator's budget and human render (SCRUM-751).

The rendered rule body is what every agent tool reads, so its size is a contract: a layer that grows
past its budget, or a body past the total, fails `rules check` rather than being noticed later. Each
rule file also gets a human page generated from the same bytes, and this holds that both exist and
are the same content the render would write.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import rules  # noqa: E402 - the script is imported once its own directory is on the path

ROOT = Path(__file__).resolve().parents[2]


class TheRuleGenerator(unittest.TestCase):
    def setUp(self) -> None:
        self.config = rules.load_config(ROOT)
        self.manifest = rules.load_upstream(ROOT)
        self.layers, _ = rules.render_layers(ROOT, self.config, self.manifest)
        self.body, _ = rules.render_body(ROOT, self.config, self.manifest)

    def test_the_copy_passes_its_own_check(self) -> None:
        problems, _ = rules.check(ROOT)
        self.assertEqual(problems, [])

    def test_every_rule_file_has_a_human_page(self) -> None:
        outputs, _ = rules.render_human(ROOT, self.config, self.manifest)
        directory = Path(self.config["human"]["dir"])
        self.assertIn(ROOT / directory / "README.md", outputs)
        for layer in self.layers:
            page = ROOT / directory / f"{layer['slug']}.md"
            self.assertIn(page, outputs, f"{layer['label']} has no human page")
            self.assertTrue((ROOT / page).is_file(), f"{page} is missing on disk")
            self.assertEqual(
                (ROOT / page).read_text(encoding="utf-8"),
                outputs[page],
                f"{page} is stale; run: python scripts/rules.py render",
            )

    def test_a_human_page_names_its_sources(self) -> None:
        outputs, _ = rules.render_human(ROOT, self.config, self.manifest)
        for layer in self.layers:
            content = outputs[ROOT / Path(self.config["human"]["dir"]) / f"{layer['slug']}.md"]
            self.assertIn(layer["label"], content, f"{layer['slug']} does not name its rule file")
            self.assertIn("scripts/rules.py render", content)

    def test_the_body_fits_its_budget(self) -> None:
        self.assertLessEqual(len(self.body), self.config["budgets"]["total"])
        # The ceiling every copy must stay clear of is 64,000 characters; the budget is the lower mark.
        self.assertLessEqual(len(self.body), 64_000)

    def test_a_layer_over_budget_fails(self) -> None:
        config = {**self.config, "budgets": {**self.config["budgets"], "total": 1_000}}
        with self.assertRaises(rules.RulesError) as caught:
            rules.check_budgets(config, self.layers, self.body)
        self.assertIn("budget", str(caught.exception))

    def test_a_stack_layer_over_its_own_budget_fails(self) -> None:
        config = {**self.config, "budgets": {**self.config["budgets"], "stack": 100}}
        with self.assertRaises(rules.RulesError) as caught:
            rules.check_budgets(config, self.layers, self.body)
        self.assertIn("stack", str(caught.exception))

    def test_leading_comments_are_stripped_from_a_human_page(self) -> None:
        text = "<!-- profile: x -->\n<!-- coverage-gates: y -->\n# Title\n\nBody.\n"
        self.assertEqual(rules._strip_comments(text), "# Title\n\nBody.\n")


if __name__ == "__main__":
    unittest.main()
