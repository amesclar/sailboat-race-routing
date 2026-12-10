"""Runtime configuration, read once from the environment."""

import os
from dataclasses import dataclass, field

from app.chart_data import CHART_DIR
from app.depth_mask import DEPTH_PATH
from app.land_mask import MASK_PATH
from app.version import build_stamp

# The paid extraction path (SCRUM-611) is off unless all three settings are present. A race costs
# roughly the document text (5–10k tokens for a NOR and an SI) plus the reply (2–4k), so at a small
# model's input price a race is a few cents; the two caps below keep a month inside whatever the
# owner put on the key. Neither cap is a billing guarantee: they estimate before the call and record
# what the provider reports afterwards.
DEFAULT_MAX_RUN_TOKENS = 30_000
DEFAULT_MONTH_TOKENS = 300_000
DEFAULT_MAX_OUTPUT_TOKENS = 4_000

# The service bounds itself (SCRUM-606): a plan is the expensive route, so one address gets
# `PLAN_REQUESTS_PER_MINUTE` of them, a UTC day gets `PLAN_RUNS_PER_DAY` in total, and one
# course may carry `PLAN_MAX_MARKS` marks. Each default is small enough for a crew and large
# enough that a page reload or a second look is not a refusal. The mark default is far above the
# plotter's 100 because that limit is the GPX's, not the planner's: a 101-mark course plans and
# prints, and only its GPX is refused.
DEFAULT_PLAN_REQUESTS_PER_MINUTE = 6
DEFAULT_PLAN_RUNS_PER_DAY = 100
DEFAULT_PLAN_MAX_MARKS = 500

# The chart tile route (SCRUM-712) fetches rasters the browser cannot ask for itself. A map settles
# with dozens of tiles, so this cap is two orders of magnitude above the plan's: it bounds a loop,
# not a pan.
DEFAULT_CHART_TILE_REQUESTS_PER_MINUTE = 600

# The largest body a write may declare (SCRUM-667). The two bodies whose size a caller chooses are
# the polar import and the SI/NOR document, and a real one is kilobytes; the floor is the extraction
# route, which accepts four documents of six million base64 characters each, so the global cap sits
# above that route's own limits rather than in front of them.
DEFAULT_MAX_REQUEST_BYTES = 26_214_400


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
    # The SQLite file holding the conditions payload cache and today's spend. Unset, it sits beside
    # a file database (`weather_cache.db`) and is off for an in-memory one.
    conditions_cache_path: str | None = None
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
    # The GLOBE 1 km land grid the check reads (SCRUM-694). Unset, the copy bundled beside the app
    # is used; a deployment that brings its own grid names it here, and a grid that cannot be read
    # becomes the `land_not_checked` warning rather than a refusal to plan.
    land_mask_path: str | None = None
    # The 1 km depth grid the router tests a boat's draft against (SCRUM-845). Unset, the copy
    # bundled beside the app is used; an unreadable grid makes every route say depth was not
    # checked rather than refusing to plan.
    depth_mask_path: str | None = None
    # The directory a box recorded from the page is kept in (SCRUM-917). Unset, the service takes
    # no recording and says so in one sentence: a deployment with no disk does not silently write
    # somewhere nobody named. A volume lasts until the file is deleted; a container's writable layer
    # lasts for that instance's life. See `app/depth_recording.py`.
    depth_overlay_dir: str | None = None
    # The directory of recorded chart extracts the route check reads (SCRUM-658): one adapter per
    # source, the OSM shoreline and the NOAA ENC depth and restricted areas. Unset, the copies
    # bundled beside the app are used; a deployment with its own recording names it here.
    chart_dir: str | None = None
    # The bounds every refusal names (SCRUM-606): the plan requests one address gets in a minute,
    # the plans made in a UTC day across all addresses, and the marks one plan may carry.
    plan_requests_per_minute: int = DEFAULT_PLAN_REQUESTS_PER_MINUTE
    plan_runs_per_day: int = DEFAULT_PLAN_RUNS_PER_DAY
    plan_max_marks: int = DEFAULT_PLAN_MAX_MARKS
    # The chart tile route's own minute (SCRUM-712), separate from the plan's so a chart cannot
    # spend a crew's planning budget.
    chart_tile_requests_per_minute: int = DEFAULT_CHART_TILE_REQUESTS_PER_MINUTE
    # The Google satellite base's key (SCRUM-822). Only this process sees it: it opens a Map Tiles
    # session and `/health` reports whether one is set rather than the value. Unset, the chart row
    # says why it is unavailable rather than disappearing.
    google_maps_key: str | None = None

    # The largest body a write may declare, checked before the body is read. Twenty-five mebibytes:
    # above the extraction route's four 6 MB documents, far below a chart pack.
    max_request_bytes: int = DEFAULT_MAX_REQUEST_BYTES
    # The built web bundle, when this process serves the page itself. A Cloud Run service is one
    # container on one port, so `/` and `/api` come from here instead of nginx; unset, the composed
    # stack's two containers keep their own jobs.
    web_dist: str | None = None

    @property
    def google_satellite_enabled(self) -> bool:
        """A key exists, so the Google row can open a session (SCRUM-822)."""
        return bool(self.google_maps_key)

    @property
    def extraction_configured(self) -> bool:
        """All three provider settings present; the caps have defaults and need no configuration."""
        return bool(self.extraction_api_key and self.extraction_api_url and self.extraction_model)

    @property
    def land_mask_file(self) -> str:
        """The land grid to read: the setting when one is given, else the bundled copy."""
        return self.land_mask_path or str(MASK_PATH)

    @property
    def depth_mask_file(self) -> str:
        """The depth grid to read: the setting when one is given, else the bundled copy."""
        return self.depth_mask_path or str(DEPTH_PATH)

    @property
    def chart_directory(self) -> str:
        """The chart extracts to read: the setting when one is given, else the bundled copies."""
        return self.chart_dir or str(CHART_DIR)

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
        conditions_cache_path=os.environ.get("CONDITIONS_CACHE_PATH") or None,
        extraction_api_key=os.environ.get("EXTRACTION_API_KEY") or None,
        extraction_api_url=os.environ.get("EXTRACTION_API_URL") or None,
        extraction_model=os.environ.get("EXTRACTION_MODEL") or None,
        extraction_max_run_tokens=_int_setting("EXTRACTION_MAX_RUN_TOKENS", DEFAULT_MAX_RUN_TOKENS),
        extraction_month_tokens=_int_setting("EXTRACTION_MONTH_TOKENS", DEFAULT_MONTH_TOKENS),
        extraction_max_output_tokens=_int_setting(
            "EXTRACTION_MAX_OUTPUT_TOKENS", DEFAULT_MAX_OUTPUT_TOKENS
        ),
        google_maps_key=os.environ.get("GCP_MAP_KEY") or None,
        constraints_path=os.environ.get("CONSTRAINTS_PATH") or None,
        land_mask_path=os.environ.get("LAND_MASK_PATH") or None,
        depth_mask_path=os.environ.get("DEPTH_MASK_PATH") or None,
        depth_overlay_dir=os.environ.get("DEPTH_OVERLAY_DIR") or None,
        chart_dir=os.environ.get("CHART_DIR") or None,
        plan_requests_per_minute=_int_setting(
            "PLAN_REQUESTS_PER_MINUTE", DEFAULT_PLAN_REQUESTS_PER_MINUTE
        ),
        plan_runs_per_day=_int_setting("PLAN_RUNS_PER_DAY", DEFAULT_PLAN_RUNS_PER_DAY),
        plan_max_marks=_int_setting("PLAN_MAX_MARKS", DEFAULT_PLAN_MAX_MARKS),
        chart_tile_requests_per_minute=_int_setting(
            "CHART_TILE_REQUESTS_PER_MINUTE", DEFAULT_CHART_TILE_REQUESTS_PER_MINUTE
        ),
        max_request_bytes=_int_setting("MAX_REQUEST_BYTES", DEFAULT_MAX_REQUEST_BYTES),
        web_dist=os.environ.get("WEB_DIST") or None,
    )
