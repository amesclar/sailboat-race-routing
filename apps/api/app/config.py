"""Runtime configuration, read once from the environment."""

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    """What the service needs to know about where it is running."""

    environment: str = "development"
    version: str = "0.1.0"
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
