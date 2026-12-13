"""The isochrone frontier: the fastest path found by expanding in time.

This is the first piece of what SCRUM-601 promised, split into SCRUM-642, SCRUM-643 and SCRUM-644.
It does one thing: from the start mark it holds a frontier of positions that share one instant,
sails every heading in a cone towards the finish for one step, and moves each position along the
ground vector its own boatspeed and the current at that place and hour give it. The first frontier
that reaches the finish is the route, and every point of it keeps the heading, angles and speeds
that produced it, so a reader can see why the line bends where it does.

What it deliberately does not do:

  - **No proof of dominance beyond the cell.** A cell records the arrival of the position that
    reached it, and that record is compared as a time rather than as a distance still to go: a boat
    that reaches the place later is behind there and has no better water ahead, so it is dominated
    and dropped before the next step. That keeps the frontier a wavefront rather than a filled disc,
    and it is a grid, not a proof: a position reached later through a different neighbourhood is
    dropped with it. What bounds the work is the horizon and the two caps, and each one is refused
    with its own limit named rather than by searching until it gives up.
  - **No sails.** The polar is read at its face value; a schedule with a sail per leg is SCRUM-644.
  - **Rounding sides, one mark at a time (SCRUM-759).** A confirmed mark whose rounding side the
    course states is rounded rather than crossed: the leg before it and the leg after it end at a
    point `ROUNDING_GAP_NM` off the mark, on the side that leaves the mark on the side asked for, so
    both segments pass it that way. The route says which marks steered it, and a mark with no side
    is not constrained — it is neither guessed nor silently reported as passed.
  - **No restricted areas, and land only as coarse as the grid.** A route here
    is a geometric answer, and with a land grid handed over (the endpoints hand the bundled GLOBE
    1 km one) every step is sampled against it: a candidate that enters a cell it calls land is
    dropped before it joins the frontier, so the line goes round a headland rather than across it,
    and the route says how many were dropped and where the first one was. Whether a route is
    *legal* is SCRUM-605's check, on its own route, on purpose: the two questions are different,
    and the grid sees nothing smaller than a kilometre.
  - **No schedule of its own.** One call answers "where would I sail" between two marks;
    walking a whole confirmed course mark to mark, with an arrival at each mark and a sail per leg,
    is `route_course` below (SCRUM-644), which calls this for every leg.

Determinism is a promise, not a coincidence: no wall clock is read, headings are generated in a
fixed order, and a tie is broken by that order. The same inputs give the same route, which is what
makes a saved run reproducible.

**The field is held over the course, or read around it.** `HeldField` is one reading everywhere and
`SeriesField` samples a forecast in time but not in place. `PlaceField` samples the current in place
as well (SCRUM-958): the CO-OPS prediction stations are near enough to a course to give each pass
its own water. `ProbeField` is the wind by place too (SCRUM-1082): each leg reads the wind at its
start, ahead and to either side, and each step reads the nearest two probes blended by distance. All
four say what they sampled through `describe`, and the route carries that sentence in its warnings
rather than letting a one-point forecast look like a modelled field.

**`route_course` is the leg-by-leg schedule** (SCRUM-644): the confirmed marks in order, each leg
solved by `route` from the arrival of the leg before it, so the second leg is searched in the water
the first one arrives in rather than at the gun — a plan that held the gun's reading for every
leg would hide the build or the back between marks, which is what the crew plans around. Each
leg starts on the sail the crossover table gives for its bearing and the reading at its start, and
the search then re-chooses it at every step with the same change penalty, so the polar is scaled by
the sail that step's own wind and course call for (SCRUM-1082). The leg and the plan name the sails
they flew, so a change inside a leg is reported rather than averaged away.
"""

from app.route_checks import (
    _direction,
    _first_land,
    _first_shallow,
    _gate,
    _rounding_points,
    _rounding_warnings,
    _Shallow,
)
from app.route_course import (
    RoutedCourse,
    RoutedLeg,
    route_course,
    route_plan,
)
from app.route_engine import (
    route,
)
from app.route_geometry import (
    DEFAULT_CELL_NM,
    DEFAULT_HEADING_STEP_DEG,
    DEFAULT_MAX_EVALUATIONS,
    DEFAULT_MAX_STEPS,
    DEFAULT_MAX_TURN_DEG,
    DEFAULT_STEP_SECONDS,
    LAND_SAMPLE_NM,
    MAX_ABSOLUTE_LATITUDE,
    MAX_HORIZON_SECONDS,
    MIN_GROUND_SPEED_KNOTS,
    ROUNDING_GAP_NM,
    CurrentPlaces,
    CurrentReading,
    HeldField,
    LatLon,
    PlaceField,
    Rounding,
    Route,
    RoutePoint,
    SeriesField,
    VectorField,
    _advance,
    _cell,
    _fan,
    _ground_vector,
    _Node,
    _path_nm,
    _twa,
    shortest_step_seconds,
    step_for_speed,
)
from app.route_wind import (
    ProbeField,
    WindProbe,
    probe_points,
)

__all__ = [
    "CurrentPlaces",
    "CurrentReading",
    "DEFAULT_CELL_NM",
    "DEFAULT_HEADING_STEP_DEG",
    "DEFAULT_MAX_EVALUATIONS",
    "DEFAULT_MAX_STEPS",
    "DEFAULT_MAX_TURN_DEG",
    "DEFAULT_STEP_SECONDS",
    "HeldField",
    "LAND_SAMPLE_NM",
    "LatLon",
    "MAX_ABSOLUTE_LATITUDE",
    "MAX_HORIZON_SECONDS",
    "MIN_GROUND_SPEED_KNOTS",
    "PlaceField",
    "ProbeField",
    "ROUNDING_GAP_NM",
    "Rounding",
    "Route",
    "RoutePoint",
    "RoutedCourse",
    "RoutedLeg",
    "SeriesField",
    "VectorField",
    "WindProbe",
    "_Node",
    "_Shallow",
    "_advance",
    "_cell",
    "_direction",
    "_fan",
    "_first_land",
    "_first_shallow",
    "_gate",
    "_ground_vector",
    "_path_nm",
    "_rounding_points",
    "_rounding_warnings",
    "_twa",
    "probe_points",
    "route",
    "route_course",
    "route_plan",
    "shortest_step_seconds",
    "step_for_speed",
]
