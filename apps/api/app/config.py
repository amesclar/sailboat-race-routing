"""Runtime configuration, read once from the environment."""

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    """What the service needs to know about where it is running."""

    environment: str = "development"
    version: str = "0.1.0"


def get_settings() -> Settings:
    """Build the settings from the process environment."""
    return Settings(environment=os.environ.get("APP_ENV", "development"))
