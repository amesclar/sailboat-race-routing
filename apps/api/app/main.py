"""HTTP entry point for the race planner API.

The skeleton serves a health endpoint and the domain API: boats and their inventory, polar sets,
events with legs, courses, the runs pinned to them, the wind, current and tide for a point and
window, the capped extraction path that turns a race's PDFs into the same SI/NOR document a chat
would return, and the isochrone route between the first and last mark of a confirmed course.
"""

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import JSONResponse

from app.api import router
from app.config import Settings, get_settings
from app.db import build_engine, build_session_factory, database_url
from app.extract import ExtractionService
from app.extract_api import router as extraction_router
from app.limits import PlanLimiter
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
    # The service bounds itself (SCRUM-606): one address's minute, the UTC day's runs and the
    # largest course it will plan. The counts are rows, so a restart is not a fresh day.
    application.state.limiter = PlanLimiter(
        engine,
        per_minute=config.plan_requests_per_minute,
        per_day=config.plan_runs_per_day,
        max_marks=config.plan_max_marks,
    )

    @application.get("/health")
    def health() -> JSONResponse:
        """Report the build, and whether each data source the settings name is present.

        A source named in a setting but missing on disk is a 503 naming the setting: a service
        reading conditions from a directory that is not there would refuse every plan, and a
        graph that only says "ok" would hide it. The body names whether a key is set, never its
        value.
        """
        data_sources = {
            "conditions_recordings": "set" if config.conditions_recordings else "not set",
            "constraints": "set" if config.constraints_path else "not set",
            "extraction": "configured" if config.extraction_configured else "not configured",
        }
        missing: list[str] = []
        if config.conditions_recordings and not Path(config.conditions_recordings).is_dir():
            missing.append("CONDITIONS_RECORDINGS")
        if config.constraints_path and not Path(config.constraints_path).is_file():
            missing.append("CONSTRAINTS_PATH")
        body: dict[str, object] = {
            "status": "degraded" if missing else "ok",
            "service": "api",
            "environment": config.environment,
            "version": config.version,
            "extraction": data_sources["extraction"],
            "data_sources": data_sources,
            "missing": missing,
        }
        return JSONResponse(body, status_code=503 if missing else 200)

    application.include_router(router)
    application.include_router(extraction_router)
    application.include_router(routing_router)
    application.include_router(validation_router)
    return application


app = create_app()
