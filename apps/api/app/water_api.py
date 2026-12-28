"""`POST /v1/water-coverage`: the pre-plan check for water current and depth (SCRUM-1373).

Plan Setup asks this before it sends a plan request: does a recorded current station reach every
mark, and does the course lie inside a recorded depth box? When no station is in range the route
answers the future-tense notice the Plan Setup screen shows and the page does not plan. Wind is
not checked here: a wind refusal still comes from the plan endpoint in its own words.

The answer uses the same recorded station table and depth grid as the planner, so the notice
before the request and the plan warning after it cannot disagree (SCRUM-1368, SCRUM-1373).
"""

from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app import currents, depth_mask
from app.config import get_settings
from app.geo import distance_nm
from app.planning import NO_DEPTH_SENTENCE, course_in_depth_box
from app.validation_api import PositionIn
from app.weather import STATION_RADIUS_NM

router = APIRouter(prefix="/v1", tags=["weather"])

CURRENT_NOTICE_FUTURE = (
    "Water current data is not available for this area. No water current station is within "
    "{radius} nm of this course. The plan will use wind and wave data only."
)


class WaterCoverageIn(BaseModel):
    """The course marks in sailing order; two marks make a course."""

    positions: list[PositionIn] = Field(min_length=2)


class WaterCoverageOut(BaseModel):
    """Whether current and depth cover the course, and the notice to show when they do not."""

    current_station_in_range: bool
    in_depth_box: bool
    notice: str | None


def _station_reaches(latitude: float, longitude: float) -> bool:
    """Whether any recorded current station is within the planner's radius of this point."""
    return any(
        distance_nm((latitude, longitude), (station.latitude, station.longitude))
        <= STATION_RADIUS_NM
        for station in currents.load().stations
    )


@router.post("/water-coverage", response_model=WaterCoverageOut)
def water_coverage(payload: WaterCoverageIn) -> WaterCoverageOut:
    """Answer whether a current station reaches every mark and whether the course is in a box."""
    positions = [(point.latitude, point.longitude) for point in payload.positions]
    covered = all(_station_reaches(latitude, longitude) for latitude, longitude in positions)
    settings = get_settings()
    mask = depth_mask.read_all(settings.depth_mask_file, settings.depth_overlay_dir)
    marks = [("", latitude, longitude) for latitude, longitude in positions]
    in_box = course_in_depth_box(marks, mask)
    notice: str | None = None
    if not covered:
        notice = CURRENT_NOTICE_FUTURE.format(radius=f"{STATION_RADIUS_NM:g}")
        if not in_box:
            notice = f"{notice} {NO_DEPTH_SENTENCE}"
    return WaterCoverageOut(
        current_station_in_range=covered,
        in_depth_box=in_box,
        notice=notice,
    )
