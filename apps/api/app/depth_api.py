"""`GET /v1/depth`: which water the depth check covers, and what it was recorded from (SCRUM-880).

The route carries no boat and needs no course. It answers the question a crew has before a plan:
*is my water in the recording?* The page compares the answer with the marks on screen; the API is
the one place that knows the boxes, so it is the one place that says them.

A missing or unreadable asset is an answer, not a refusal: `available: false` with no boxes, which
the page shows as "depth is not checked" rather than an error nobody can act on.
"""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter
from pydantic import BaseModel

from app import depth_mask
from app.config import get_settings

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


@router.get("/depth", response_model=DepthOut)
def depth() -> DepthOut:
    """The recorded boxes the router checks a boat's draft against, or that there are none."""
    mask = depth_mask.read(get_settings().depth_mask_file)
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
