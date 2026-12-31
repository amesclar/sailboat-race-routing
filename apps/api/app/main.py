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
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app import chart_data, depth_mask, land_mask, version
from app.api import router
from app.chart_api import router as chart_router
from app.config import Settings, get_settings
from app.db import build_engine, build_session_factory, database_url
from app.depth_api import router as depth_router
from app.depth_recording import DepthRecorder
from app.extract import ExtractionService
from app.extract_api import router as extraction_router
from app.limits import PlanLimiter, TileLimiter, WorkLimiter
from app.models import Base
from app.routing_api import router as routing_router
from app.security_headers import SecurityHeaders
from app.seed import seed_generic_boats
from app.upgrade import (
    add_boat_tuning_and_type_link,
    add_mark_role,
    add_missing_columns,
    move_polars_to_hulls,
    remove_course_kind,
    rewrite_estimated_sources,
)
from app.validation_api import router as validation_router
from app.water_api import router as water_router
from app.weather import (
    CachedSource,
    ConditionsService,
    LiveSource,
    PackageTransport,
    RecordedSource,
    WeatherGridService,
)
from app.weather_cache import WeatherCache, default_cache_path
from app.weather_usage import UpstreamUsage
from feedback.api import build_router as build_feedback_router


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
    # A database from the build before the boat's `type` gets the column and its default here, so
    # a volume that outlives a deploy keeps its boats (SCRUM-676).
    add_missing_columns(engine)
    # A table stored against a boat in the build before this one moves to the boat's hull here
    # (SCRUM-973), keeping the boat's own numbers on a hull of its own.
    move_polars_to_hulls(engine)
    # The seeded class-table source loses its old ORC/PHRF wording on a store from before
    # SCRUM-1213; a fresh store is seeded with the neutral sentence below.
    rewrite_estimated_sources(engine)
    # The boat tuning values and the boat-type link (SCRUM-1206): existing boats read 1.00, 0.02,
    # 90 s and 15 s and link to their type; a fresh store is unchanged.
    add_boat_tuning_and_type_link(engine)
    # The mark's role (SCRUM-1420): existing marks read as `round`; a fresh store has the column.
    add_mark_role(engine)
    # Course provenance is gone (SCRUM-1454): an old store drops the `kind` column.
    remove_course_kind(engine)
    application.state.session_factory = build_session_factory(engine)
    # The hulls this build holds a table for start as generic boats, so a fresh store offers a
    # boat to plan with (SCRUM-947). A hull the store already has is left alone.
    with application.state.session_factory() as session:
        seed_generic_boats(session)
        session.commit()
    # A recording makes the stack offline and reproducible; without one the service fetches live.
    cache_path = (
        Path(config.conditions_cache_path)
        if config.conditions_cache_path
        else default_cache_path(url or database_url())
    )
    usage = UpstreamUsage(cache_path) if cache_path is not None else None
    source: RecordedSource | LiveSource | CachedSource = (
        RecordedSource(Path(config.conditions_recordings))
        if config.conditions_recordings
        else LiveSource(PackageTransport(usage))
    )
    if cache_path is not None:
        source = CachedSource(source, WeatherCache(cache_path))
    # The settings, for the routes that read one at request time: the Google session route needs
    # the key, and a test needs to stand a different one in.
    application.state.settings = config
    application.state.conditions = conditions or ConditionsService(source)
    # The weather grid reads the same conditions source, so its batch calls share the cache and
    # the 30-minute lifetime the point answers use (SCRUM-1488).
    application.state.grid = WeatherGridService(application.state.conditions)
    application.state.usage = usage
    # The paid path is built either way: unconfigured it refuses with 503 and a pointer at the
    # paste-in path, which is more useful than a route that is missing from the schema.
    application.state.extraction = extraction or ExtractionService(
        application.state.session_factory, config
    )
    # Where a box recorded from the page is kept (SCRUM-917). A deployment that names no directory
    # takes no recording and says so; the jobs live in this process, and the boxes on its disk.
    application.state.depth_recorder = DepthRecorder(config.depth_overlay_dir)
    # The service bounds itself (SCRUM-606): one address's minute, the UTC day's runs and the
    # largest course it will plan. The counts are rows, so a restart is not a fresh day.
    application.state.limiter = PlanLimiter(
        engine,
        per_minute=config.plan_requests_per_minute,
        per_day=config.plan_runs_per_day,
        max_marks=config.plan_max_marks,
    )
    # The gate on every route that creates work (SCRUM-667): the plan, its three exports, the route,
    # the validation and the paid extraction path, all counted by path so a route added later is
    # counted too, and the request-body cap checked before the body is read.
    application.add_middleware(
        WorkLimiter,
        limiter=application.state.limiter,
        max_bytes=config.max_request_bytes,
    )
    # The chart tile route bounds itself too (SCRUM-712), on its own counter: a map asks for dozens
    # of tiles as it settles, and that must not spend a crew's planning budget.
    application.state.tile_limiter = TileLimiter(
        engine, per_minute=config.chart_tile_requests_per_minute
    )
    # Every response carries the security headers (SCRUM-998). Added after the work limiter, so its
    # refusals (413 and 429) carry them too: this is the outermost of the two middlewares.
    application.add_middleware(SecurityHeaders)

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
            # The land grid ships with the image rather than arriving by setting, so it is the one
            # source whose absence is a build fault: it makes every route say land was not checked,
            # but it does not take the service out of rotation, so it is reported and not a 503.
            "land_mask": "ready" if land_mask.available(config.land_mask_file) else "missing",
            # Recorded chart extracts, bundled the same way (SCRUM-658). Like the grid, a copy that
            # cannot be read costs the check its shoals and restricted areas and is reported rather
            # than taking the service out of rotation.
            "chart": "ready" if chart_data.available(config.chart_directory) else "missing",
            # The depth grid the router tests a draft against (SCRUM-845), bundled like the others:
            # unreadable, routes plan and say depth was not checked. The boxes recorded from the
            # page are read beside it (SCRUM-917), so `/health` names the grid a plan will use.
            "depth": (
                "ready"
                if depth_mask.available_all(config.depth_mask_file, config.depth_overlay_dir)
                else "missing"
            ),
            "extraction": "configured" if config.extraction_configured else "not configured",
        }
        missing: list[str] = []
        if config.conditions_recordings and not Path(config.conditions_recordings).is_dir():
            missing.append("CONDITIONS_RECORDINGS")
        if config.constraints_path and not Path(config.constraints_path).is_file():
            missing.append("CONSTRAINTS_PATH")
        if config.chart_dir and not Path(config.chart_dir).is_dir():
            missing.append("CHART_DIR")
        if config.depth_mask_path and not Path(config.depth_mask_path).is_file():
            missing.append("DEPTH_MASK_PATH")
        body: dict[str, object] = {
            "status": "degraded" if missing else "ok",
            "service": "api",
            "environment": config.environment,
            # Asked for on every request: a dev server that outlives a merge then names the code
            # it is serving, not the commit it started on.
            "version": version.build_stamp(),
            "extraction": data_sources["extraction"],
            # The page reads this to offer the Google satellite row (SCRUM-822): a key is the only
            # thing that can open its session, and the row says so when there is none.
            "google_satellite_enabled": config.google_satellite_enabled,
            "conditions": config.conditions_source,
            # Today's weighted calls, from the provider's own cost header; zero when the cache file
            # is off (an in-memory database) or nothing has been asked yet.
            "upstream_spend_today": round(usage.today(), 3) if usage is not None else 0.0,
            "data_sources": data_sources,
            "missing": missing,
        }
        return JSONResponse(body, status_code=503 if missing else 200)

    routers = (
        router,
        extraction_router,
        routing_router,
        validation_router,
        chart_router,
        depth_router,
        water_router,
    )
    for item in routers:
        application.include_router(item)

    # The feedback endpoint is the vendored tool (SCRUM-650) and keeps the prefix it ships with,
    # `/api/feedback`, because that is the path its dialog posts to. It is mounted once and outside
    # `routers`, so `serve_bundle` does not add a second `/api` in front of it; nginx and the dev
    # proxy pass that one path through untrimmed for the same reason. Unconfigured it answers
    # `503`, and `GET` names the variables a deployment is missing.
    application.include_router(build_feedback_router())

    bundle = Path(config.web_dist) if config.web_dist else None
    if bundle is not None and bundle.is_dir():
        serve_bundle(application, bundle, routers)
    return application


app = create_app()
