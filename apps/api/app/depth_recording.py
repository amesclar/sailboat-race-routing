"""Record water depth for a course's box, on the server (SCRUM-917).

A crew whose course lies outside every recorded box can press a button in the planning modal. The
server fetches the NOAA ENC `DEPARE` depth areas for that box, writes them as a recording, and grids
them with `app/depth_grid.py` — the code `scripts/build-depth-mask.py` calls, not a copy of it. The
result is a one-box overlay asset, and the loader merges it with the committed grid, so the notice
stops for that course and a plan tests its draft.

**Where the overlay lives, and how long it lasts.** `DEPTH_OVERLAY_DIR` names the directory; the
recorder writes `<box>.bin.z` and the recording beside it, and the loader reads every `*.bin.z` in
it. Nothing is kept in the process, because a request that ends must not take the box with it.

- A deployment with a volume sets the directory to it, and a recording lasts until someone deletes
  the file: the development stack uses the API's data volume at `/data/depth-overlay`.
- A deployment with no disk of its own — a Cloud Run service — sets `DEPTH_OVERLAY_DIR` to a path on
  the instance's writable layer, `/tmp/depth-overlay`, and the recording lasts for that instance's
  life: a restart, a new revision or a cold start loses it, and the page says so before the press.
  A recording that must outlive the deployment is committed as a recording and a rebuilt asset in a
  pull request, as SCRUM-914 did for the Whidbey water — the overlay is a convenience, not a store.
- A deployment that sets no directory has no recording: the route answers one sentence saying so,
  rather than writing somewhere nobody named.

The fetch is paged: the service returns at most 1,000 areas per answer, and a box the size of the
San Juan recording holds 6,951. A page is short of the page size only sometimes: the service can
return fewer than 1,000 features and still set `exceededTransferLimit`, so the recorder pages while
that flag is true (or a full page arrives) and stops at an empty or final short page (SCRUM-1429).
A failed fetch is retried once; a box already recorded, or already being recorded, answers the
existing job rather than building a second grid.
"""

from __future__ import annotations

import gzip
import hashlib
import json
import os
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

from app import depth_grid, depth_mask

# The service and layer the recorded extracts came from (SCRUM-658): NOAA ENC Direct to GIS,
# `enc_harbour`, layer 227 is Depth_Area. `outSR=4326` asks for longitude and latitude in degrees.
SERVICE_URL = (
    "https://gis.charttools.noaa.gov/arcgis/rest/services/encdirect/enc_harbour/MapServer/227/query"
)
# How far past the course the box reaches: a mark on the edge of the water needs the depth outside
# it, and a boat does not sail on a line.
PAD_DEG = 0.05
# The largest box one recording may take, in degrees on a side. Round Whidbey's water is 0.55 by
# 0.60; a box past this is a mistake in the request, not a course.
MAX_SPAN_DEG = 4.0
# The service's own page size, and the offset that asks for the next one.
PAGE = 1_000
# One answer's deadline, and the pause before the one retry a failed fetch gets.
TIMEOUT_S = 60
RETRY_PAUSE_S = 2.0

# What every job's source string repeats, so a warning names where the depth came from.
SOURCE = depth_grid.SOURCE


class RecordingRefused(Exception):
    """The request cannot be taken, with the one sentence the page shows."""


class BoxTooLarge(RecordingRefused):
    """The requested box is past the limit, which is the request's fault and not the service's."""


class FetchFailed(Exception):
    """The service did not answer, in the one sentence the page shows."""


@dataclass(frozen=True)
class Bounds:
    """A box in degrees, as a course gives it."""

    west: float
    south: float
    east: float
    north: float

    def padded(self) -> Bounds:
        """The box with `PAD_DEG` of water on every side."""
        return Bounds(
            west=self.west - PAD_DEG,
            south=self.south - PAD_DEG,
            east=self.east + PAD_DEG,
            north=self.north + PAD_DEG,
        )

    @property
    def span(self) -> tuple[float, float]:
        """Its width and height in degrees."""
        return self.east - self.west, self.north - self.south

    def snapped(self) -> Bounds:
        """The whole grid cells that hold the box: the shape the recorder works in."""
        box = depth_grid.box_for(self.west, self.south, self.east, self.north)
        return Bounds(
            west=round(box.west, 6),
            south=round(box.south, 6),
            east=round(box.east, 6),
            north=round(box.north, 6),
        )

    @property
    def key(self) -> str:
        """A name for this box that is the same on every request for it."""
        return f"{self.west:.4f},{self.south:.4f},{self.east:.4f},{self.north:.4f}"

    @property
    def job_id(self) -> str:
        """The job's id: the box's key in a short, stable form."""
        return hashlib.sha1(self.key.encode()).hexdigest()[:12]


@dataclass
class Job:
    """One recording: the box, where it has reached, and what it produced."""

    bounds: Bounds
    name: str = ""
    state: str = "queued"
    day: date | None = None
    source: str | None = None
    reason: str | None = None
    started: datetime = field(default_factory=lambda: datetime.now(UTC))

    @property
    def id(self) -> str:
        return self.bounds.job_id

    @property
    def finished(self) -> bool:
        return self.state in {"done", "failed"}


def _page(bounds: Bounds, offset: int, *, timeout: float = TIMEOUT_S) -> dict[str, Any]:
    """One page of depth areas for the box, as the service's GeoJSON."""
    query = urllib.parse.urlencode(
        {
            "f": "geojson",
            "where": "1=1",
            "outFields": "DRVAL1,DRVAL2,DSNM",
            "outSR": "4326",
            "inSR": "4326",
            "geometry": f"{bounds.west},{bounds.south},{bounds.east},{bounds.north}",
            "geometryType": "esriGeometryEnvelope",
            "spatialRel": "esriSpatialRelIntersects",
            "orderByFields": "OBJECTID",
            "resultOffset": offset,
            "resultRecordCount": PAGE,
            "returnGeometry": "true",
        }
    )
    try:
        with urllib.request.urlopen(f"{SERVICE_URL}?{query}", timeout=timeout) as answer:
            body = answer.read()
    except urllib.error.HTTPError as error:
        raise FetchFailed(f"the depth service answered {error.code}") from error
    except (urllib.error.URLError, TimeoutError, OSError) as error:
        raise FetchFailed(f"the depth service did not answer within {timeout:.0f} s") from error
    try:
        document: Any = json.loads(body)
    except ValueError as error:
        raise FetchFailed(
            "the depth service answered with something that is not GeoJSON"
        ) from error
    if not isinstance(document, dict):
        raise FetchFailed("the depth service answered with something that is not GeoJSON")
    if "error" in document:
        message = document["error"].get("message") if isinstance(document["error"], dict) else None
        raise FetchFailed(f"the depth service refused the query: {message or 'no reason given'}")
    return document


def fetch_areas(bounds: Bounds, *, timeout: float = TIMEOUT_S) -> list[dict[str, Any]]:
    """Every depth area under the box, paged past the service's 1,000-area answer.

    A box with no depth area at all is refused by name: an empty grid would say the water is
    unrecorded after the crew was told the recording had finished.
    """
    features: list[dict[str, Any]] = []
    offset = 0
    while True:
        document = _page(bounds, offset, timeout=timeout)
        page = document.get("features") or []
        features.extend(page)
        if not page:
            break
        # The service can send a short page and still say more remain (SCRUM-1429): trust the flag
        # over the page size, and keep the full-page rule for answers that carry no flag.
        more = document.get("exceededTransferLimit") is True or len(page) >= PAGE
        if not more:
            break
        offset += len(page)
    if not features:
        raise RecordingRefused("the depth service has no depth areas in this box")
    return features


def _atomic_write(path: Path, body: bytes) -> None:
    """Write `body` to `path` so a reader sees the old file or the new one, never half of either."""
    temporary = path.with_name(f".{path.name}.part")
    temporary.write_bytes(body)
    os.replace(temporary, path)


class DepthRecorder:
    """The boxes being recorded, and the ones already recorded, for this process.

    One box runs at a time: a course needs one, and a second job in flight would spend the same
    minute of service for no answer a crew is waiting on. A box already recorded answers a job that
    is done rather than rebuilding it, which is also what a second press of the same button gets.
    """

    def __init__(
        self,
        directory: str | None,
        *,
        fetch: Callable[[Bounds], list[dict[str, Any]]] = fetch_areas,
    ) -> None:
        self._directory = Path(directory) if directory else None
        self._fetch = fetch
        self._jobs: dict[str, Job] = {}
        self._lock = threading.Lock()

    @property
    def enabled(self) -> bool:
        """Whether this deployment named a place to keep a recording."""
        return self._directory is not None

    @property
    def directory(self) -> Path | None:
        return self._directory

    def get(self, job_id: str) -> Job | None:
        """The job with this id, as the page's status line asks for it."""
        with self._lock:
            for job in self._jobs.values():
                if job.id == job_id:
                    return _copy(job)
        return None

    def start(self, bounds: Bounds, name: str = "") -> Job:
        """Take the box, or say in one sentence why it cannot: already done, running, too big."""
        directory = self._directory
        if directory is None:
            raise RecordingRefused(
                "this deployment has no place to keep a recording: DEPTH_OVERLAY_DIR is not set"
            )
        span = bounds.padded().span
        if span[0] > MAX_SPAN_DEG or span[1] > MAX_SPAN_DEG:
            raise BoxTooLarge(
                f"the course box is {span[0]:.2f} by {span[1]:.2f} degrees;"
                f" one recording covers at most {MAX_SPAN_DEG:.0f} degrees square"
            )
        box = bounds.padded().snapped()
        key = box.key
        with self._lock:
            known = self._jobs.get(key)
            if known is not None:
                return _copy(known)
            done = self._recorded(box)
            if done is not None:
                self._jobs[key] = done
                return _copy(done)
            running = [job for job in self._jobs.values() if not job.finished]
            if running:
                raise RecordingRefused(
                    "another recording is running; one box is recorded at a time, so try again "
                    "in a minute"
                )
            job = Job(bounds=box, name=name.strip())
            self._jobs[key] = job
        threading.Thread(target=self._run, args=(job,), name=f"depth-{job.id}", daemon=True).start()
        return _copy(job)

    def _recorded(self, bounds: Bounds) -> Job | None:
        """A finished job for a box whose asset is already on disk, or `None`."""
        directory = self._directory
        if directory is None:
            return None
        path = directory / f"{bounds.key}.bin.z"
        if not path.is_file():
            return None
        mask = depth_mask.read(path)
        if mask is None or not mask.boxes:
            return None
        box = mask.boxes[0]
        return Job(
            bounds=bounds,
            name=box.name,
            state="done",
            day=box.retrieved or mask.retrieved_at.date(),
            source=mask.source,
        )

    def _run(self, job: Job) -> None:
        """Fetch and grid one box, naming the stage as it goes and one sentence when it stops."""
        try:
            self._move(job, "fetching")
            day, source = self._record_with_retry(job)
        except RecordingRefused as error:
            self._fail(job, str(error))
        except FetchFailed as error:
            self._fail(job, str(error))
        except Exception:  # noqa: BLE001 - a job that dies must still say so, not hang at "gridding"
            self._fail(job, "the recording stopped on an error the server did not name")
        else:
            with self._lock:
                job.state = "done"
                job.day = day
                job.source = source

    def _record_with_retry(self, job: Job) -> tuple[date, str]:
        """The box, with one retry when the service did not answer the first time."""
        directory = self._directory
        assert directory is not None  # `start` refuses a deployment without a store
        try:
            return self._record(job, directory)
        except FetchFailed:
            time.sleep(RETRY_PAUSE_S)
            self._move(job, "fetching")
            return self._record(job, directory)

    def _record(self, job: Job, directory: Path) -> tuple[date, str]:
        """Fetch and grid the box, naming the grid stage between the two halves."""
        features = self._fetch(job.bounds)
        # The build reads the recording from disk, so the fetch's answer is written first and the
        # stage line says "gridding" only when the grid work has started.
        self._move(job, "gridding")
        day, source = _write_box(job, directory, features)
        return day, source

    def _move(self, job: Job, state: str) -> None:
        with self._lock:
            job.state = state

    def _fail(self, job: Job, reason: str) -> None:
        with self._lock:
            job.state = "failed"
            job.reason = reason


def _copy(job: Job) -> Job:
    """A job the caller may hold while the worker changes the real one."""
    return Job(
        bounds=job.bounds,
        name=job.name,
        state=job.state,
        day=job.day,
        source=job.source,
        reason=job.reason,
        started=job.started,
    )


def _write_box(job: Job, directory: Path, features: list[dict[str, Any]]) -> tuple[date, str]:
    """Write the recording and its asset for a job whose fetch has finished."""
    day = datetime.now(UTC).date()
    box = job.bounds
    box_name = job.name.strip() or f"Course at {box.west:.3f}, {box.south:.3f}"
    directory.mkdir(parents=True, exist_ok=True)
    recording_path = directory / f"{box.key}.geojson.gz"
    document = {
        "type": "FeatureCollection",
        "metadata": {
            "source": "NOAA ENC Direct to GIS, encdirect/enc_harbour, Depth_Area (DEPARE)",
            "licence": "public domain: a U.S. Government work, 17 U.S.C. 105",
            "service": SERVICE_URL,
            "query_box": {
                "west": box.west,
                "south": box.south,
                "east": box.east,
                "north": box.north,
            },
            "retrieved_at": f"{day.isoformat()}T00:00:00Z",
            "areas": len(features),
            "notice": (
                "The service says it is not intended for navigation and is updated weekly; this "
                "copy is a recording, not a chart."
            ),
        },
        "features": features,
    }
    encoded = json.dumps(document, separators=(",", ":")).encode()
    _atomic_write(recording_path, gzip.compress(encoded, 9))
    cells = depth_grid.box_for(box.west, box.south, box.east, box.north)
    recording = depth_grid.Recording(
        name=box_name,
        path=recording_path,
        west=cells.west,
        south=cells.south,
        cols=cells.cols,
        rows=cells.rows,
        retrieved=day.isoformat(),
    )
    _atomic_write(directory / f"{box.key}.bin.z", depth_grid.build([recording]))
    depth_mask.clear_cache()
    return day, f"{SOURCE}: {box_name}"
