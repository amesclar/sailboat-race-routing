"""Runtime configuration, read once from the environment."""

import os
from dataclasses import dataclass, field

from app.version import build_stamp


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


def get_settings() -> Settings:
    """Build the settings from the process environment."""
    return Settings(
        environment=os.environ.get("APP_ENV", "development"),
        conditions_recordings=os.environ.get("CONDITIONS_RECORDINGS") or None,
    )
