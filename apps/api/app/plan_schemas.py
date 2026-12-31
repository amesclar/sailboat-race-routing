"""The plan, the run and the route: what the planning routes accept and return (SCRUM-999)."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class SailRuleIn(BaseModel):
    """One band of the crossover table: a sail, the angles and winds it is for, and its factor."""

    sail: str = Field(min_length=1, max_length=120)
    twa_min: float = Field(ge=0, le=180)
    twa_max: float = Field(ge=0, le=180)
    tws_min: float = Field(ge=0)
    tws_max: float = Field(ge=0)
    factor: float = Field(gt=0)

    @model_validator(mode="after")
    def _ordered_band(self) -> SailRuleIn:
        """Refuse a band whose ends are the wrong way round, before anything is planned."""
        if self.twa_min > self.twa_max:
            raise ValueError(f"{self.sail}: TWA band {self.twa_min}–{self.twa_max} is reversed")
        if self.tws_min > self.tws_max:
            raise ValueError(f"{self.sail}: TWS band {self.tws_min}–{self.tws_max} is reversed")
        return self


WaypointKind = Literal["start", "tack", "gybe", "sail_change", "user"]


class HardWaypointIn(BaseModel):
    """A waypoint a plan or route must pass through (SCRUM-1420): its id and its position."""

    id: str = Field(min_length=1, max_length=40)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)


class WaypointOut(BaseModel):
    """One waypoint of a plan: id, position, kind, order and the user-moved flag (SCRUM-1420)."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    latitude: float
    longitude: float
    kind: WaypointKind
    order: int = 0
    user_moved: bool = False


def _unique_hard_waypoints(waypoints: list[HardWaypointIn] | None) -> None:
    """Refuse two hard waypoints with one id: the plan could not tell them apart."""
    if not waypoints:
        return
    seen: set[str] = set()
    for waypoint in waypoints:
        if waypoint.id in seen:
            raise ValueError(f"hard_waypoints: waypoint id '{waypoint.id}' appears more than once")
        seen.add(waypoint.id)


_POSTED_WEATHER = ("conditions", "conditions_source", "conditions_series")


def _refuse_posted_weather(data: object) -> object:
    """Refuse a request that posts weather: planning reads the series from the model itself."""
    if isinstance(data, dict) and any(data.get(key) is not None for key in _POSTED_WEATHER):
        raise ValueError(
            "conditions: a request cannot post its own weather; the server fetches the wind and "
            "current series from the model. Remove conditions, conditions_source and "
            "conditions_series from the request."
        )
    return data


class PlanIn(BaseModel):
    """A leg to plan from a posted course, one polar and the conditions it is walked with.

    The API always reads the wind and current series itself at the start and along the route,
    asking `model` when it is named and its own chain otherwise (SCRUM-891, SCRUM-1495). A request
    that posts weather is refused at the schema boundary: there is no hand-entered path.
    `crossover` is optional: left out, the evaluator's starting table is used and the plan says
    so through the sails it names. `starts_at` must carry a timezone — every time in the plan
    follows from it.
    `hard_waypoints` is optional (SCRUM-1420): the waypoints the plan must pass through.
    """

    course_id: int
    boat_id: int
    polar_set_id: int
    starts_at: datetime
    # The wind model to ask. Left out, the planner asks HRRR and then GFS, as the readout does.
    model: str | None = None
    crossover: list[SailRuleIn] | None = Field(default=None, min_length=1)
    # The waypoints the plan must pass through (SCRUM-1420); left out, the planner is free.
    hard_waypoints: list[HardWaypointIn] | None = None
    step_seconds: float = Field(default=5.0, gt=0, le=3600)
    # The four tuning values (SCRUM-1206): left out, the boat's own value is used. A value sent
    # here overrides the boat for this plan only and is saved with the plan, not on the boat.
    change_margin: float | None = Field(default=None, ge=0, lt=1, allow_inf_nan=False)
    adjustment_factor: float | None = Field(default=None, ge=0.5, le=1.5, allow_inf_nan=False)
    sail_change_penalty_seconds: int | None = Field(default=None, ge=0, le=600)
    tack_gybe_penalty_seconds: int | None = Field(default=None, ge=0, le=180)
    # A plan always routes over the water (SCRUM-1465). A stored or older client body may still
    # carry a `route` flag; it is ignored, so `route: false` has no effect.

    @model_validator(mode="before")
    @classmethod
    def _refuse_posted_weather(cls, data: object) -> object:
        """A request cannot post weather: the server fetches the wind and current series itself."""
        return _refuse_posted_weather(data)

    @model_validator(mode="after")
    def _unique_waypoints(self) -> PlanIn:
        _unique_hard_waypoints(self.hard_waypoints)
        return self


class SavedTrackPointOut(BaseModel):
    """One point of a routed leg's solved line, with the reading that steered it (SCRUM-1124)."""

    model_config = ConfigDict(from_attributes=True)

    latitude: float
    longitude: float
    arrived_at: datetime
    # Heading steered and true wind angle at this point. Null on a plan saved before SCRUM-1124.
    heading_deg: float | None = None
    twa_deg: float | None = None


class ManoeuvreOut(BaseModel):
    """One tack or gybe on a routed leg, at the point the turn arrives at (SCRUM-1124)."""

    model_config = ConfigDict(from_attributes=True)

    kind: Literal["tack", "gybe"]
    latitude: float
    longitude: float
    arrived_at: datetime


class LegSailChangeOut(BaseModel):
    """A sail change inside one leg: what goes up, how far along, and how long after the start."""

    model_config = ConfigDict(from_attributes=True)

    sail: str
    distance_nm: float
    from_seconds: float
    latitude: float
    longitude: float


class PlanGapOut(BaseModel):
    """A leg the water will not let the boat sail, and why (SCRUM-1105)."""

    model_config = ConfigDict(from_attributes=True)

    index: int
    from_waypoint: str
    to_waypoint: str
    reason: str


class PlanLegOut(BaseModel):
    """One leg of a schedule, from the numbers it was sailed on to when it arrives."""

    model_config = ConfigDict(from_attributes=True)

    index: int
    from_waypoint: str
    to_waypoint: str
    from_mark: str
    to_mark: str
    bearing_deg: float
    distance_nm: float
    twa_deg: float
    tws_knots: float
    wind_from_deg: float
    current_set_deg: float
    current_drift_knots: float
    boat_speed_knots: float
    ground_speed_knots: float
    sail: str
    outside_range: bool
    started_at: datetime
    arrived_at: datetime
    warnings: list[str] = []
    # The line the router solved for this leg (SCRUM-921). Empty when the plan walked the marks, so
    # a reader can tell a routed leg from a chord without asking how the plan was made.
    points: list[SavedTrackPointOut] = []
    # The tacks and gybes the routed line makes (SCRUM-1124). Empty on a walked leg, on a straight
    # line, and on a plan saved before the track points carried a heading and TWA.
    manoeuvres: list[ManoeuvreOut] = []
    # `planned`, `gap` or `provisional` (SCRUM-1105). A gap is a hole the crew must move a mark to
    # close; the legs after it are estimated.
    state: str = "planned"
    # The wind at the leg's arrival (SCRUM-1103). A leg longer than a model hour reads a different
    # wind at each end; a plan saved before that change, or a routed leg, carries none.
    end_wind_from_deg: float | None = None
    end_tws_knots: float | None = None
    # The changes the leg makes after it starts (SCRUM-1104). Empty when the sail it starts with
    # lasts to the mark, and on a plan saved before the sail was chosen along the leg.
    sail_changes: list[LegSailChangeOut] = []


class DepthPlanOut(BaseModel):
    """One depth plan (SCRUM-1420): elapsed time, track, message and warning flag."""

    model_config = ConfigDict(from_attributes=True)

    elapsed_seconds: float
    track: list[SavedTrackPointOut] = Field(default_factory=list)
    message: str | None = None
    warning: bool = False


class DepthPlansOut(BaseModel):
    """The baseline and alternate depth plans, and which one is shown by default (SCRUM-1420).

    `shown` is `baseline` when it exists, else `alternate`, else null; the baseline is the plan
    in known-depth water, the alternate a faster plan that may cross unknown depth.
    """

    model_config = ConfigDict(from_attributes=True)

    baseline: DepthPlanOut | None = None
    alternate: DepthPlanOut | None = None
    shown: Literal["baseline", "alternate"] | None = None


class PlanOut(BaseModel):
    """A whole schedule, its totals, and every reason a reader should not trust a number."""

    model_config = ConfigDict(from_attributes=True)

    legs: list[PlanLegOut]
    distance_nm: float
    duration_seconds: float
    arrived_at: datetime
    warnings: list[str]
    # The gaps the plan carries, in order (SCRUM-1105). Empty is a plan that can be sailed as drawn.
    gaps: list[PlanGapOut] = []
    # The planner's waypoints (SCRUM-1420): id, position, kind, order and whether a user moved it.
    waypoints: list[WaypointOut] = Field(default_factory=list)
    # The baseline and alternate depth plans (SCRUM-1420), with the one shown by default.
    depth_plans: DepthPlansOut = Field(default_factory=DepthPlansOut)


class SavedPlanIn(BaseModel):
    """A plan to keep: an optional name, and the request that produces the numbers (SCRUM-839)."""

    name: str | None = Field(default=None, max_length=120)
    request: PlanIn


class SavedPlanPatch(BaseModel):
    """A saved plan's new name."""

    name: str = Field(min_length=1, max_length=120)


class SavedPlanSummaryOut(BaseModel):
    """One line in a leg's list of saved plans: enough to choose one, not the schedule."""

    id: int
    leg_id: int
    name: str
    created_at: datetime
    starts_at: datetime
    legs: int
    distance_nm: float
    duration_seconds: float
    arrived_at: datetime
    warnings: int


class SavedPlanLegOut(PlanLegOut):
    """A saved leg: the numbers it froze, and the line a routed leg was sailed along."""


class SavedPlanDocument(BaseModel):
    """A saved plan's schedule, read back as it was written."""

    legs: list[SavedPlanLegOut]
    distance_nm: float
    duration_seconds: float
    arrived_at: datetime
    warnings: list[str]
    waypoints: list[WaypointOut] = Field(default_factory=list)
    depth_plans: DepthPlansOut = Field(default_factory=DepthPlansOut)


class SavedPlanOut(BaseModel):
    """A saved plan: the schedule it froze, and the inputs it was computed from."""

    id: int
    leg_id: int
    name: str
    created_at: datetime
    plan: SavedPlanDocument
    inputs: dict[str, Any]
    # Set when the plan was saved under an older planning model version (SCRUM-1206): it names
    # the areas that changed and asks the crew to plan the route again.
    model_note: str | None = None


class RunIn(BaseModel):
    """A run to plan: which leg, and the boat, polars and course it is planned from."""

    name: str = Field(min_length=1, max_length=120)
    leg_id: int
    boat_id: int
    polar_set_id: int
    course_id: int


class RunOut(BaseModel):
    """A saved run, with the snapshot it pinned."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    leg_id: int
    name: str
    created_at: datetime
    pins: dict[str, Any]


class RunDocument(BaseModel):
    """A saved run as a file: what export writes, and what import must accept unchanged.

    `pins` is carried verbatim. Import never re-reads the boat, the polars or the course — doing
    so would let an edit since the export change what the imported run was planned from.
    """

    format: Literal["sailboat-run/v1"] = "sailboat-run/v1"
    name: str = Field(min_length=1, max_length=120)
    exported_at: datetime
    pins: dict[str, Any]


class RouteIn(BaseModel):
    """A leg to route: a confirmed course, one polar, and the weather the server fetches.

    The API reads the wind and current series itself and samples the router at each step
    (SCRUM-1495); a request that posts weather is refused at the schema boundary. The search
    settings are the caller's because the grid is the answer's resolution: a coarser cell is a
    faster answer to a different question, and the route says which one it gave. `change_margin`
    is the crossover table's change penalty, so the sail a leg is given cannot flap between two
    rules a hundredth of a knot apart.
    """

    course_id: int
    boat_id: int
    polar_set_id: int
    starts_at: datetime
    # The wind model to ask. Left out, the router asks HRRR and then GFS.
    model: str | None = None
    step_seconds: float = Field(default=120.0, gt=0, le=3600)
    heading_step_deg: float = Field(default=15.0, gt=0, le=90)
    max_turn_deg: float = Field(default=90.0, ge=0, le=180)
    cell_nm: float = Field(default=0.1, gt=0, le=5)
    max_steps: int = Field(default=600, ge=1, le=10000)
    # The waypoints the route must pass through (SCRUM-1420); left out, the router is free.
    hard_waypoints: list[HardWaypointIn] | None = None
    # The same four tuning values as PlanIn (SCRUM-1206): left out, the boat's own value is used.
    change_margin: float | None = Field(default=None, ge=0, lt=1, allow_inf_nan=False)
    adjustment_factor: float | None = Field(default=None, ge=0.5, le=1.5, allow_inf_nan=False)
    sail_change_penalty_seconds: int | None = Field(default=None, ge=0, le=600)
    tack_gybe_penalty_seconds: int | None = Field(default=None, ge=0, le=180)
    name: str | None = Field(default=None, max_length=120)

    @model_validator(mode="before")
    @classmethod
    def _refuse_posted_weather(cls, data: object) -> object:
        """A request cannot post weather: the server fetches the wind and current series itself."""
        return _refuse_posted_weather(data)

    @model_validator(mode="after")
    def _unique_waypoints(self) -> RouteIn:
        _unique_hard_waypoints(self.hard_waypoints)
        return self


class RoutePointOut(BaseModel):
    """One point of a route and the reading that put it there."""

    model_config = ConfigDict(from_attributes=True)

    index: int
    latitude: float
    longitude: float
    arrived_at: datetime
    heading_deg: float
    twa_deg: float
    tws_knots: float
    wind_from_deg: float
    boat_speed_knots: float
    ground_speed_knots: float
    outside_range: bool


class RouteLegOut(BaseModel):
    """One leg of a routed course: the marks it joins, the sail, and the line it was found on.

    `from_waypoint`/`to_waypoint` are the `M01..Mnn` labels of the course marks in order, the same
    ones the map, the plan's GPX and the CSV use, so a leg cannot be named one way on screen and
    another way in the file; plan waypoints use `WPnn` (SCRUM-1462). `points` keep the reading
    that put each position there.
    """

    model_config = ConfigDict(from_attributes=True)

    index: int
    from_waypoint: str
    to_waypoint: str
    sail: str
    started_at: datetime
    arrived_at: datetime
    distance_nm: float
    duration_seconds: float
    points: list[RoutePointOut]
    warnings: list[str]


class RouteOut(BaseModel):
    """The route, its totals, and every reason not to trust it as an exact answer."""

    field: str
    legs: list[RouteLegOut]
    distance_nm: float
    duration_seconds: float
    arrived_at: datetime
    steps: int
    candidates: int
    refused: int
    warnings: list[str]


class RouteRunOut(BaseModel):
    """A route and the run it was saved as, so the inputs and the answer stay together."""

    run_id: int
    route: RouteOut
