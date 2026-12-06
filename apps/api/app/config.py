"""Runtime configuration, read once from the environment."""

import os
from dataclasses import dataclass, field

from app.version import build_stamp

# The paid extraction path (SCRUM-611) is off unless all three settings are present. A race costs
# roughly the document text (5–10k tokens for a NOR and an SI) plus the reply (2–4k), so at a small
# model's input price a race is a few cents; the two caps below keep a month inside whatever the
# owner put on the key. Neither cap is a billing guarantee: they estimate before the call and record
# what the provider reports afterwards.
DEFAULT_MAX_RUN_TOKENS = 30_000
DEFAULT_MONTH_TOKENS = 300_000
DEFAULT_MAX_OUTPUT_TOKENS = 4_000


def _int_setting(name: str, default: int) -> int:
    """A positive whole number from the environment, refused by name when it is not one."""
    value = (os.environ.get(name) or "").strip()
    if value == "":
        return default
    try:
        number = int(value)
    except ValueError as error:
        raise ValueError(f"{name} must be a whole number, not {value!r}") from error
    if number <= 0:
        raise ValueError(f"{name} must be greater than zero, not {number}")
    return number


@dataclass(frozen=True)
class Settings:
    """What the service needs to know about where it is running."""

    environment: str = "development"
    # The product version plus the commit (`0.0.0-abc1234`), so a screenshot of the page and a
    # `/health` response name the same build. See app/version.py.
    version: str = field(default_factory=build_stamp)
    # A directory of recorded source responses. Set, the API answers conditions from the recording
    # and never reaches the network; unset, it fetches live. The offline stack sets it in
    # compose.yaml, where the fixtures directory is mounted read-only.
    conditions_recordings: str | None = None
    # The extraction provider. The key never leaves the process: it is not returned by any route and
    # `/health` reports only whether one is set.
    extraction_api_key: str | None = None
    extraction_api_url: str | None = None
    extraction_model: str | None = None
    extraction_max_run_tokens: int = DEFAULT_MAX_RUN_TOKENS
    extraction_month_tokens: int = DEFAULT_MONTH_TOKENS
    extraction_max_output_tokens: int = DEFAULT_MAX_OUTPUT_TOKENS
    # A JSON file of land, shoal and restricted-area polygons for the route check (SCRUM-605).
    # Unset, the check still runs but says land was not looked at; it never assumes clear water.
    constraints_path: str | None = None
    # The built web bundle, when this process serves the page itself. A Cloud Run service is one
    # container on one port, so `/` and `/api` come from here instead of nginx; unset, the composed
    # stack's two containers keep their own jobs.
    web_dist: str | None = None

    @property
    def extraction_configured(self) -> bool:
        """All three provider settings present; the caps have defaults and need no configuration."""
        return bool(self.extraction_api_key and self.extraction_api_url and self.extraction_model)

    @property
    def conditions_source(self) -> str:
        """Which conditions source the process was configured with, for `/health` to report.

        A recording is a source, not a mock: whether it or the network answers is the one fact
        about the environment an operator most often gets wrong on a new deployment.
        """
        return "recorded" if self.conditions_recordings else "live"


def get_settings() -> Settings:
    """Build the settings from the process environment."""
    return Settings(
        environment=os.environ.get("APP_ENV", "development"),
        conditions_recordings=os.environ.get("CONDITIONS_RECORDINGS") or None,
        extraction_api_key=os.environ.get("EXTRACTION_API_KEY") or None,
        extraction_api_url=os.environ.get("EXTRACTION_API_URL") or None,
        extraction_model=os.environ.get("EXTRACTION_MODEL") or None,
        extraction_max_run_tokens=_int_setting("EXTRACTION_MAX_RUN_TOKENS", DEFAULT_MAX_RUN_TOKENS),
        extraction_month_tokens=_int_setting("EXTRACTION_MONTH_TOKENS", DEFAULT_MONTH_TOKENS),
        extraction_max_output_tokens=_int_setting(
            "EXTRACTION_MAX_OUTPUT_TOKENS", DEFAULT_MAX_OUTPUT_TOKENS
        ),
        constraints_path=os.environ.get("CONSTRAINTS_PATH") or None,
        web_dist=os.environ.get("WEB_DIST") or None,
    )
