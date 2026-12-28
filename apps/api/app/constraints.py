"""Route constraints: land, restricted water, rounding sides and the start and finish lines.

What this module can and cannot say is the whole point of it. It answers four questions about a
list of positions — does a segment cross a polygon, was a mark left on the side the SI names, did
the route cross the start line the right way and the finish line the right way — and nothing else.
It never decides that water is clear: with no polygon file configured it says so as a warning and
reports no obstacle finding at all, because a silent pass would be a claim nobody made.

**Where the shapes come from.** Two sources, checked together and named separately in the answer.
An operator supplies one JSON file of polygons (`CONSTRAINTS_PATH`); without it, shoals and
restricted areas are not checked and the response says so. Beside that, `app/land_mask.py` reads the
GLOBE 1 km land grid that ships with the image, so land is checked on every route even before the
OSM seamark and NOAA ENC adapters (SCRUM-658) exist — coarsely: one cell is about a kilometre, and a
cell that touches the shore counts as land. The committed polygon fixture is a synthetic square,
labelled as such; the grid is a real, coarse dataset and every finding it makes says which grid it
came from.

A mask hit is a *transit*, not a touch: the route has to enter land and come back out of it inside
one segment. A route that begins or ends in a cell the grid calls land is left to the operator's
polygons, because a finish mark on the shoreline sits inside a coastal cell and refusing it for
being "on the beach" would teach a crew to ignore the check.

**Geometry is a local projection, and each test projects around its own feature.** Points become
nautical miles east and north of a chosen centre on a Mercator whose scale is fixed at that centre
(`_project`), so a course drawn as a rhumb line stays straight and a nautical mile at the centre is
one. Distortion grows with the square of the distance from the centre, so a segment is projected
around its own midpoint and a point-in-polygon test around the point. Polygon
edge cases are refused by name when the polygon is built — a ring that crosses the antimeridian or
crosses itself cannot be tested, and saying so is better than testing it wrongly.

**A hole is water.** A depth area with an island cut out of it, or a restricted area drawn as a
hatch over the whole bay, carries inner rings (SCRUM-956): a position inside a hole is outside the
obstacle, and a segment that starts in one is clear until it crosses that hole's edge. A hole that
is not wholly inside its own ring, or that crosses itself, is refused by name like any other ring.

**Every obstacle carries its bounding box.** A segment that cannot meet an obstacle's box is not
tested against its ring, which is what makes a coastline of thousands of edges affordable.

**Refusals vs findings.** A malformed polygon file or a route with fewer than two points is a
`ConstraintRefusal` — the check cannot run, and saying "clear" would be a lie. A route that crosses
land, rounds a mark the wrong way or misses a line is a *finding*: blocking for a rule the race
would protest, warning for something nobody could check.

The code lives in `constraint_geometry.py` (the plane and the ring tests), `constraint_obstacles.py`
(the polygons and their file) and `constraint_checks.py` (the findings and `check`); this module is
the name the rest of the API imports (SCRUM-1004).
"""

from __future__ import annotations

from app.constraint_checks import (
    LAND_MIN_SAMPLES,
    LAND_SAMPLE_NM,
    ROUNDING_RADIUS_NM,
    check,
)
from app.constraint_geometry import (
    ConstraintRefusal,
    Line,
    Position,
    _segment_hits_ring,
    _segment_point,
)
from app.constraint_obstacles import (
    CROSSING_CODES,
    KINDS,
    Anchor,
    AnchorKind,
    CheckedAgainst,
    Finding,
    Level,
    Obstacle,
    ObstacleSet,
    RoundMark,
    Validation,
    load_obstacle_set,
)

__all__ = [
    "CROSSING_CODES",
    "KINDS",
    "LAND_MIN_SAMPLES",
    "LAND_SAMPLE_NM",
    "ROUNDING_RADIUS_NM",
    "Anchor",
    "AnchorKind",
    "CheckedAgainst",
    "ConstraintRefusal",
    "Finding",
    "Level",
    "Line",
    "Obstacle",
    "ObstacleSet",
    "Position",
    "RoundMark",
    "Validation",
    "_segment_hits_ring",
    "_segment_point",
    "check",
    "load_obstacle_set",
]
