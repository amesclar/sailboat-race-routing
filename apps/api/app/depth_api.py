"""`GET /v1/depth` and the recording routes (SCRUM-880, SCRUM-917).

The first route answers the question a crew has before a plan: *is my water in the recording?* It
carries no boat and needs no course. The page compares the answer with the marks on screen; the API
is the one place that knows the boxes, so it is the one place that says them — including the boxes
recorded from the page, because the loader merges them with the committed grid.

The two recording routes let a crew whose course lies outside every box record that water. `POST`
takes the box and answers at once with a job; `GET` follows the job. The work is in
`app/depth_recording.py`, and where the recording is kept is that module's decision to explain.

A missing or unreadable asset is an answer, not a refusal: `available: false` with no boxes, which
the page shows as "depth is not checked" rather than an error nobody can act on.
"""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from app import depth_mask
from app.config import get_settings
from app.depth_recording import Bounds, BoxTooLarge, DepthRecorder, Job, RecordingRefused

router = APIRouter(prefix="/v1", tags=["depth"])


class BoxOut(BaseModel):
    """One recorded box, as the two corners a reader can put on a chart, and its own day."""

    name: str
    west: float
    south: float
    east: float
    north: float
    # The day this box's recording was fetched (SCRUM-914); the asset's day when it carries none.
    retrieved_at: date


class DepthOut(BaseModel):
    """What the grid covers, and the recording it was built from."""

    available: bool
    source: str | None
    retrieved_at: date | None
    cell_deg: float | None
    boxes: list[BoxOut]


class RecordingIn(BaseModel):
    """A course's box, and the name the notice will use for the recorded water."""

    west: float
    south: float
    east: float
    north: float
    name: str = ""


class RecordingOut(BaseModel):
    """One recording job: its box, the stage it has reached, and what it produced."""

    id: str
    state: str
    name: str
    west: float
    south: float
    east: float
    north: float
    day: date | None
    source: str | None
    reason: str | None


def _answer(job: Job) -> RecordingOut:
    """One job as the route answers it: its box, its stage, and the day when there is one."""
    return RecordingOut(
        id=job.id,
        state=job.state,
        name=job.name,
        west=round(job.bounds.west, 4),
        south=round(job.bounds.south, 4),
        east=round(job.bounds.east, 4),
        north=round(job.bounds.north, 4),
        day=job.day,
        source=job.source,
        reason=job.reason,
    )


def _recorder(request: Request) -> DepthRecorder:
    """The process's recorder, which `create_app` puts on its state."""
    recorder = getattr(request.app.state, "depth_recorder", None)
    if not isinstance(recorder, DepthRecorder):
        raise HTTPException(status_code=503, detail="this service has no depth recorder")
    return recorder


@router.get("/depth", response_model=DepthOut)
def depth() -> DepthOut:
    """The recorded boxes the router checks a boat's draft against, or that there are none."""
    settings = get_settings()
    mask = depth_mask.read_all(settings.depth_mask_file, settings.depth_overlay_dir)
    if mask is None:
        return DepthOut(available=False, source=None, retrieved_at=None, cell_deg=None, boxes=[])
    return DepthOut(
        available=True,
        source=mask.source,
        retrieved_at=mask.retrieved_at.date(),
        cell_deg=depth_mask.CELL_DEG,
        boxes=[
            BoxOut(
                name=box.name,
                west=box.west,
                south=box.south,
                east=box.east,
                north=box.north,
                retrieved_at=box.retrieved or mask.retrieved_at.date(),
            )
            for box in mask.boxes
        ],
    )


@router.post("/depth/recordings", response_model=RecordingOut, status_code=202)
def start_recording(body: RecordingIn, request: Request) -> RecordingOut:
    """Take a course's box for recording, or answer the job it already has."""
    if not (-180 <= body.west < body.east <= 180 and -90 <= body.south < body.north <= 90):
        raise HTTPException(
            status_code=400,
            detail=(
                "the box is not a box: the west edge must lie west of the east edge, and the "
                "south edge south of the north edge, in degrees"
            ),
        )
    recorder = _recorder(request)
    if not recorder.enabled:
        raise HTTPException(
            status_code=503,
            detail=(
                "this deployment has no place to keep a recording: DEPTH_OVERLAY_DIR is not set"
            ),
        )
    try:
        job = recorder.start(
            Bounds(west=body.west, south=body.south, east=body.east, north=body.north), body.name
        )
    except BoxTooLarge as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except RecordingRefused as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    return _answer(job)


@router.get("/depth/recordings/{job_id}", response_model=RecordingOut)
def recording(job_id: str, request: Request) -> RecordingOut:
    """One recording's stage, or 404 when this process has no such job."""
    job = _recorder(request).get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="no recording has this id")
    return _answer(job)
