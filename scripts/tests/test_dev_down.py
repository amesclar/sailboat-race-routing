"""`./dev down` stops the stack `./dev up` started (SCRUM-900).

The dev overlay names its web service `web-dev`, and only `compose.dev.yaml` defines it. A down that
loaded `compose.yaml` alone did not know the name: it stopped the API, could not remove the network
the running container held, and the next `./dev up` refused 5173 with the Docker engine named as if it
were a stranger. These checks are static because the alternative is running Docker in a unit test.
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEV = ROOT / "dev"


def the_script() -> str:
    return DEV.read_text(encoding="utf-8")


def the_case(command: str) -> str:
    """The body of one `case` arm of `dev`, from its word to its closing `;;`."""
    match = re.search(
        rf"^\t{command}\)(.*?);;",
        the_script(),
        re.MULTILINE | re.DOTALL,
    )
    assert match is not None, f"dev has no {command} case"
    return match.group(1)


def the_function(name: str) -> str:
    """The body of one shell function in `dev`, from its name to the closing brace."""
    match = re.search(
        rf"^{name}\(\) \{{(.*?)^\}}",
        the_script(),
        re.MULTILINE | re.DOTALL,
    )
    assert match is not None, f"dev has no {name} function"
    return match.group(1)


class TheLocalLoop(unittest.TestCase):
    def test_up_loads_the_dev_overlay(self) -> None:
        self.assertIn("compose.dev.yaml", the_script())
        self.assertIn("$overlay up", the_case("up"))

    def test_down_stops_the_services_up_started(self) -> None:
        """The same file set as `up`, so the `web-dev` container is stopped with the rest."""
        down = the_case("down")
        self.assertIn("$overlay down", down)
        self.assertIn("--remove-orphans", down)

    def test_down_still_stops_the_production_shaped_stack(self) -> None:
        """`./dev stack` loads `compose.yaml` alone, so that file set is stopped too."""
        self.assertIn("docker compose down", the_case("down"))

    def test_down_passes_its_flags_to_compose(self) -> None:
        """SCRUM-1111: `./dev down -v` is the fresh store, so the flag must reach compose."""
        down = the_case("down")
        self.assertIn("shift", down)
        self.assertEqual(down.count('"$@"'), 2, down)
        self.assertIn('$overlay down --remove-orphans "$@"', down)
        self.assertIn('docker compose down --remove-orphans "$@"', down)
        self.assertLess(down.index("shift"), down.index('"$@"'))

    def test_the_usage_says_what_the_flag_removes(self) -> None:
        """A flag the help does not name is a flag nobody knows the store depends on (SCRUM-1111)."""
        self.assertIn("-v removes the store", the_script())

    def test_reset_pulls_before_it_starts(self) -> None:
        """One command reaches the commit develop holds, then starts both services from it."""
        reset = the_function("reset")
        self.assertIn("git pull --ff-only", reset)
        self.assertIn("$overlay down", reset)
        self.assertIn("$overlay up", reset)

    def test_reset_names_the_build_it_serves(self) -> None:
        """The API's own answer is compared with the checkout, so the page cannot pass for current."""
        reset = the_function("reset")
        self.assertIn("/health", reset)
        self.assertIn("-$want", reset)

    def test_up_takes_the_recorded_flag(self) -> None:
        """SCRUM-974: live is the default, so the flag is the one that asks for the recording."""
        self.assertIn('recorded_weather "${2:-}"', the_case("up"))

    def test_the_recorded_flag_sets_the_recording(self) -> None:
        """`--recorded` names the committed weekend; `--live` is accepted and does nothing."""
        body = the_function("recorded_weather")
        self.assertIn("--recorded", body)
        self.assertIn("export CONDITIONS_RECORDINGS=/fixtures/weather", body)
        self.assertIn("--live", body)

    def test_the_overlay_asks_for_live_weather_unless_told(self) -> None:
        """The no-colon default is what tells an unset variable from an empty one (SCRUM-974)."""
        overlay = (ROOT / "compose.dev.yaml").read_text(encoding="utf-8")
        self.assertIn("CONDITIONS_RECORDINGS: ${CONDITIONS_RECORDINGS-}", overlay)
        self.assertNotIn("${CONDITIONS_RECORDINGS-/fixtures/weather}", overlay)

    def test_reset_refuses_a_tree_with_changes(self) -> None:
        """A reset must not throw away work: it stops before any git command can move the tree."""
        reset = the_function("reset")
        self.assertIn("git status --porcelain", reset)
        self.assertIn("uncommitted", reset)
        self.assertLess(reset.index("git status --porcelain"), reset.index("git switch"))

    def test_reset_follows_the_freeze_branch_or_develop(self) -> None:
        """SCRUM-1413: a round follows docs/freeze.json; with no round open reset follows develop."""
        reset = the_function("reset")
        self.assertIn("freeze_branch", reset)
        self.assertIn("git fetch origin", reset)
        self.assertIn('branch=develop', reset)
        self.assertIn('git switch "$branch"', reset)
        self.assertIn('git pull --ff-only origin "$branch"', reset)
        self.assertIn('--track "origin/$branch"', reset)
        self.assertIn("branch:   %s", reset)
        helper = the_function("freeze_branch")
        self.assertIn("docs/freeze.json", helper)
        self.assertIn('record.get("round")', helper)
        self.assertIn('record.get("branch")', helper)
