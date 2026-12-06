"""HTTP entry point for the race planner API.

The skeleton serves a health endpoint and the domain API: boats and their inventory, polar sets,
events with legs, courses, the runs pinned to them, the wind, current and tide for a point and
window, the capped extraction path that turns a race's PDFs into the same SI/NOR document a chat
would return, and the isochrone route between the first and last mark of a confirmed course.
"""

from pathlib import Path

from fastapi import FastAPI

from app.api import router
from app.config import Settings, get_settings
from app.db import build_engine, build_session_factory, database_url
from app.extract import ExtractionService
from app.extract_api import router as extraction_router
from app.models import Base
from app.routing_api import router as routing_router
from app.validation_api import router as validation_router
from app.weather import ConditionsService, LiveSource, RecordedSource


def create_app(
    settings: Settings | None = None,
    url: str | None = None,
    conditions: ConditionsService | None = None,
    extraction: ExtractionService | None = None,
) -> FastAPI:
    """Build the application. Tests pass their own settings, database and services."""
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
    # The paid path is built either way: unconfigured it refuses with 503 and a pointer at the
    # paste-in path, which is more useful than a route that is missing from the schema.
    application.state.extraction = extraction or ExtractionService(
        application.state.session_factory, config
    )

    @application.get("/health")
    def health() -> dict[str, str]:
        """Report that the process is up, where it runs, and whether a key is configured."""
        return {
            "status": "ok",
            "service": "api",
            "environment": config.environment,
            "version": config.version,
            "extraction": "configured" if config.extraction_configured else "not configured",
        }

    application.include_router(router)
    application.include_router(extraction_router)
    application.include_router(routing_router)
    application.include_router(validation_router)
    return application


app = create_app()
