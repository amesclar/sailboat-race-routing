"""The printed plan's page (SCRUM-1048): the stylesheet names its paper and its margin.

A page size is not something a screen can measure, so the browser runner cannot test it: the rule
lives in `apps/web/src/index.css` and this file reads those bytes, the way the documentation tests
read a path. The plan's tables are held by `apps/web/src/PlanPrint.test.tsx`.

Letter because the app reads in feet, miles and knots and the crew's water is Puget Sound; A4 is one
line away if a crew asks.
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STYLESHEET = ROOT / "apps" / "web" / "src" / "index.css"
PAGE_RULE = re.compile(r"@page\s*\{([^}]*)\}")


class ThePrintedPage(unittest.TestCase):
    def setUp(self) -> None:
        self.css = STYLESHEET.read_text(encoding="utf-8")

    def test_the_page_names_its_size_and_margin(self) -> None:
        """Letter portrait and a 12 mm margin, so a sheet looks the same on any printer."""
        rule = PAGE_RULE.search(self.css)
        self.assertIsNotNone(rule)
        body = rule.group(1) if rule else ""
        self.assertIn("size: letter portrait", body)
        self.assertIn("margin: 12mm", body)

    def test_the_rule_follows_the_screen_s_print_block(self) -> None:
        """The screen's print block comes first; the sheet's own declaration is at the foot."""
        self.assertGreater(self.css.index("@page"), self.css.index("@media print"))
