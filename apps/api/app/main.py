"""HTTP entry point for the race planner API.

The skeleton serves a health endpoint and the domain API: boats and their inventory, polar sets,
events with legs, courses, the runs pinned to them, the wind, current and tide for a point and
window, the capped extraction path that turns a race's PDFs into the same SI/NOR document a chat
would return, and the isochrone route between the first and last mark of a confirmed course.

One container can also serve the page. A Cloud Run service gets one port, so `WEB_DIST` makes this
process answer `/` and `/api` as nginx does in the composed stack; unset, it answers only its own
routes and nginx keeps the browser's single origin.
"""

from collections.abc import Sequence
from pathlib import Path

from fastapi import APIRouter, FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api import router
from app.config import Settings, get_settings
from app.db import build_engine, build_session_factory, database_url
from app.extract import ExtractionService
from app.extract_api import router as extraction_router
from app.models import Base
from app.routing_api import router as routing_router
from app.validation_api import router as validation_router
from app.weather import ConditionsService, LiveSource, RecordedSource


def bundle_file(root: Path, path: str) -> Path:
    """The file the bundle holds at this path, or its `index.html` for a client-side route.

    The bundle's own directory is the boundary: a path that resolves outside it (`..`) is a page,
    not a file, so the process cannot be asked to read the filesystem beside the bundle.
    """
    candidate = (root / path).resolve()
    if path and candidate.is_file() and candidate.is_relative_to(root):
        return candidate
    return root / "index.html"


def serve_bundle(application: FastAPI, bundle: Path, routers: Sequence[APIRouter]) -> None:
    """Serve the built page from this process, beside the API it already answers.

    The bundle was built for one origin and asks for `/api/v1/...`, the paths nginx proxies in the
    composed stack, so the same routers are registered under `/api` here. `/v1` stays available for
    callers talking to the API directly, which is what the tests and the smoke test do.
    """
    root = bundle.resolve()
    for item in routers:
        application.include_router(item, prefix="/api")

    assets = root / "assets"
    if assets.is_dir():
        application.mount("/assets", StaticFiles(directory=assets), name="assets")

    @application.get("/{path:path}", include_in_schema=False)
    def page(path: str) -> FileResponse:
        """A file the bundle holds, or the page itself for a route only the browser knows."""
        return FileResponse(bundle_file(root, path))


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
            "conditions": config.conditions_source,
        }

    routers = (router, extraction_router, routing_router, validation_router)
    for item in routers:
        application.include_router(item)

    bundle = Path(config.web_dist) if config.web_dist else None
    if bundle is not None and bundle.is_dir():
        serve_bundle(application, bundle, routers)
    return application


app = create_app()
