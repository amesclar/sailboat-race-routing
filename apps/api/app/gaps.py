"""The pre-flight's data gaps (SCRUM-944): where the sources a plan reads have no data.

The route check used to report only what it could see. A course that ran over water the depth
recording does not cover planned without a word, and the crew found out at the chart table. This
module walks each leg and asks one question per source: is there data here? The answer is a `Gap` at
the first point of each leg where the answer is no.

**A gap never blocks a plan.** The owner's answer (2026-12-10) is that the planner walks the course,
says where it has no data, and plans through it with a warning; the crew decides whether to move a
waypoint. So every gap is a warning, and a gap is named by its leg and its point, which the response
turns into the waypoint the list shows.

Only the sources this process holds are tested here: the depth recording. Wind, current and wave are
fetched by the page, so the page names theirs from the answer it already has.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Protocol


class DepthCoverage(Protocol):
    """What this pass needs from a depth source: which grid it is, and whether it covers a point.

    A protocol, not the router's `DepthGrid`: this asks only where there is data, never whether the
    boat fits, so it works on a mask read without a draft and on a test's rectangle.
    """

    @property
    def source(self) -> str:
        """Which recording this is, in the words the finding repeats."""
        ...

    def covers(self, latitude: float, longitude: float) -> bool:
        """Whether the recording has a cell at this position."""
        ...


# The finding code a gap carries in the route check, so the page can say one sentence over them.
GAP_CODE = "depth_gap"

# How far apart the samples are. A quarter of a nautical mile is finer than the 1 km depth cell,
# so a gap the recording does not cover cannot be skipped between two samples.
GAP_SPACING_NM = 0.25

# The earth's degrees of latitude in nautical miles: the scale a leg is measured on here.
NM_PER_DEGREE = 60.0


@dataclass(frozen=True)
class Gap:
    """One place a source has no data: its leg, the point, and the words a person reads."""

    source: str
    leg: int
    latitude: float
    longitude: float
    message: str
    evidence: str


def _length_nm(start: tuple[float, float], end: tuple[float, float]) -> float:
    """A leg's length in nautical miles, on a plane scaled at its middle latitude."""
    scale = math.cos(math.radians((start[0] + end[0]) / 2.0))
    east = (end[1] - start[1]) * scale
    north = end[0] - start[0]
    return math.hypot(east, north) * NM_PER_DEGREE


def find_gaps(
    positions: list[tuple[float, float]],
    *,
    depth: DepthCoverage,
    spacing_nm: float = GAP_SPACING_NM,
) -> tuple[Gap, ...]:
    """The first point of each leg the depth recording does not cover, in leg order.

    One gap per leg is enough to name the leg and the place: five identical rows for one hole would
    bury the next leg's hole. A leg the recording covers end to end gives no gap.
    """
    gaps: list[Gap] = []
    for index, (start, end) in enumerate(zip(positions, positions[1:], strict=False)):
        steps = max(1, math.ceil(_length_nm(start, end) / spacing_nm))
        for step in range(steps + 1):
            latitude = start[0] + (end[0] - start[0]) * step / steps
            longitude = start[1] + (end[1] - start[1]) * step / steps
            if not depth.covers(latitude, longitude):
                evidence = f"the {depth.source} covers no cell at this point"
            else:
                # Inside a box with no recorded depth area is unknown depth too (SCRUM-1419).
                shallow = getattr(depth, "shallow", None)
                if shallow is None or shallow(latitude, longitude) is not None:
                    continue
                evidence = f"the {depth.source} records no depth at this point"
            gaps.append(
                Gap(
                    source="depth",
                    leg=index + 1,
                    latitude=latitude,
                    longitude=longitude,
                    message=(
                        f"The depth recording has no data along leg {index + 1}; the route was "
                        "checked through it anyway."
                    ),
                    evidence=evidence,
                )
            )
            break
    return tuple(gaps)
