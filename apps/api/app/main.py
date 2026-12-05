"""HTTP entry point for the race planner API.

The skeleton serves a health endpoint and the domain API: boats and their inventory, polar sets,
events with legs, courses, the runs pinned to them, and the wind, current and tide for a point and
window. Routing arrives in a later increment.
"""

from pathlib import Path

from fastapi import FastAPI

from app.api import router
from app.config import Settings, get_settings
from app.db import build_engine, build_session_factory, database_url
from app.models import Base
from app.weather import ConditionsService, LiveSource, RecordedSource


def create_app(
    settings: Settings | None = None,
    url: str | None = None,
    conditions: ConditionsService | None = None,
) -> FastAPI:
    """Build the application. Tests pass their own settings, database and conditions source."""
    config = settings or get_settings()
    application = FastAPI(title="Sailboat race routing", version=config.version)

    engine = build_engine(url or database_url())
    Base.metadata.create_all(engine)
    application.state.session_factory = build_session_factory(engine)
    # A recording makes the stack offline and reproducible; without one the service fetches live.
    application.state.conditions = conditions or ConditionsService(
        RecordedSource(Path(config.conditions_recordings))
        if config.conditions_recordings
        else LiveSource()
    )

    @application.get("/health")
    def health() -> dict[str, str]:
        """Report that the process is up, and where it thinks it is running."""
        return {
            "status": "ok",
            "service": "api",
            "environment": config.environment,
            "version": config.version,
        }

    application.include_router(router)
    return application


app = create_app()
