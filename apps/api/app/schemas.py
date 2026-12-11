"""The JSON the API accepts and returns.

The models are the contract: a field the client sends that is not here is ignored by pydantic's
defaults only where the router says so, and a value that cannot be stored (an empty name, a leg
numbered zero, a course kind that is neither official nor verified) is refused before any write.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class SailIn(BaseModel):
    """A sail to add to an inventory."""

    name: str = Field(min_length=1, max_length=120)


class SailOrder(BaseModel):
    """Every sail of one boat, in the order the crew wants them."""

    ids: list[int] = Field(min_length=1)


class SailOut(BaseModel):
    """One sail, with the position the crew gave it."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    position: int


class BoatIn(BaseModel):
    """A boat to create; its inventory starts from the default sails."""

    name: str = Field(min_length=1, max_length=120)
    # The hull, so the list can read `J/120 - Margaret II` (SCRUM-676). Left out, it is the class.
    type: str = Field(default="J/120", min_length=1, max_length=40)
    loa_m: float | None = None
    beam_m: float | None = None
    draft_m: float | None = None


class BoatPatch(BaseModel):
    """The fields a boat edit may change; anything left out is untouched."""

    name: str | None = Field(default=None, min_length=1, max_length=120)
    type: str | None = Field(default=None, min_length=1, max_length=40)
    loa_m: float | None = None
    beam_m: float | None = None
    draft_m: float | None = None


class BoatOut(BaseModel):
    """A boat and its inventory, with the version a run pins."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    type: str
    loa_m: float | None
    beam_m: float | None
    draft_m: float | None
    version: int
    # When the boat was saved: two boats of one class and name are told apart by it (SCRUM-966).
    created_at: datetime
    sails: list[SailOut]


class PolarPointIn(BaseModel):
    """One cell of a polar table."""

    twa_deg: float = Field(ge=0, le=180)
    tws_knots: float = Field(gt=0)
    speed_knots: float = Field(ge=0)


class PolarPointOut(PolarPointIn):
    """One cell of a stored polar table."""

    model_config = ConfigDict(from_attributes=True)


class BoatTypeIn(BaseModel):
    """A hull a crew adds, with the one polar table every boat of it starts from (SCRUM-951).

    The table is read exactly as **Import a table** reads one: CSV text or a base64 workbook, with
    the row and the column that hold the grid named. The class the hull belongs to is whatever the
    crew types, because no published list of hulls is complete.
    """

    name: str = Field(min_length=1, max_length=40)
    loa_m: float | None = Field(default=None, gt=0)
    beam_m: float | None = Field(default=None, gt=0)
    draft_m: float | None = Field(default=None, gt=0)
    format: Literal["csv", "xlsx"] = "csv"
    data: str = Field(min_length=1)
    source: str = Field(default="", max_length=60)
    header_row: int = Field(default=0, ge=0)
    twa_column: int = Field(default=0, ge=0)


class BoatTypeOut(BaseModel):
    """A stored hull, and where its default table came from."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    loa_m: float | None
    beam_m: float | None
    draft_m: float | None
    source: str
    created_at: datetime


class PolarSetIn(BaseModel):
    """A performance table with where it came from and how much to trust it."""

    name: str = Field(min_length=1, max_length=120)
    source: str = Field(min_length=1, max_length=240)
    confidence: Literal["measured", "estimated", "generic"]
    points: list[PolarPointIn] = Field(min_length=1)


class PolarSetOut(BaseModel):
    """A stored performance table, with the hull that owns it (SCRUM-973)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    boat_type_id: int
    name: str
    source: str
    confidence: str
    version: int
    points: list[PolarPointOut]


class PolarSpeedOut(BaseModel):
    """A boatspeed read out of a polar, with the label that says whether to trust it.

    `outside_range` is True when the query was held at the edge of the table rather than
    interpolated, which is the difference between a prediction and a clamp.
    """

    speed_knots: float
    twa_deg: float
    tws_knots: float
    outside_range: bool
    confidence: str
    source: str


class PolarImportIn(BaseModel):
    """A polar file to import: CSV text, or a base64 Excel workbook.

    The confidence is chosen by the importer, not sniffed from the file: only a person knows whether
    a table was measured, lifted from a class page or estimated.

    `header_row` and `twa_column` are the column-mapping step: the 0-based row that holds the wind
    speeds (blank lines and `#` comments are skipped first) and the 0-based column that holds the
    wind angle. The defaults read the plain shape the parser has always accepted.
    """

    name: str = Field(min_length=1, max_length=120)
    format: Literal["csv", "xlsx"] = "csv"
    data: str = Field(min_length=1)
    source: str | None = Field(default=None, max_length=240)
    confidence: Literal["measured", "estimated", "generic"] = "measured"
    header_row: int = Field(default=0, ge=0)
    twa_column: int = Field(default=0, ge=0)


class PolarEstimateIn(BaseModel):
    """The hull dimensions a parametric polar is estimated from."""

    name: str = Field(min_length=1, max_length=120)
    loa_m: float = Field(gt=0)
    beam_m: float | None = Field(default=None, gt=0)
    draft_m: float | None = Field(default=None, gt=0)


class ConditionsIn(BaseModel):
    """One wind vector and one current vector as a person enters them.

    `wind_from_deg` is where the wind blows from, the way a forecast gives it; `current_set_deg`
    is where the water sets towards. Both are degrees true.
    """

    wind_from_deg: float = Field(ge=0, lt=360)
    wind_knots: float = Field(gt=0)
    current_set_deg: float = Field(ge=0, lt=360)
    current_drift_knots: float = Field(ge=0)


class ConditionsSourceIn(BaseModel):
    """Where a plan's conditions came from, when they were fetched rather than typed.

    This travels back with the plan so the sheet can print it. It is the client's account of the
    provenance block it received, not a claim the server verifies: a plan is a pure function of
    what it was posted, and re-fetching on export would let the weather move between the screen and
    the paper.
    """

    source: str = Field(min_length=1, max_length=240)
    mode: Literal["forecast", "archived", "prediction"]
    retrieved_at: datetime
    resolution_km: float | None = Field(default=None, gt=0)
    detail: str | None = Field(default=None, max_length=480)
    # The wind model the crew chose, when they chose one (SCRUM-842). Absent means the planner's own
    # HRRR-then-GFS chain answered, so a saved run and a printed sheet tell the two apart.
    model: str | None = Field(default=None, max_length=80)


class ForecastModelOut(BaseModel):
    """One wind model a plan may be made with, and the numbers a crew judges it by (SCRUM-842)."""

    id: str
    label: str
    resolution_km: float
    area: str
    update_hours: int
    forecast_horizon_hours: int
    archive_starts_on: date


class WindSampleOut(BaseModel):
    """One hour of wind: the direction it blows from, and its speed."""

    at: datetime
    from_deg: float
    knots: float


class CurrentSampleOut(BaseModel):
    """One hour of current: the direction it sets towards, and its drift."""

    at: datetime
    set_deg: float
    drift_knots: float


class WaveSampleOut(BaseModel):
    """One hour of model waves, shown for reference and never used to plan."""

    at: datetime
    height_m: float
    period_s: float | None
    direction_deg: float | None


class TideSampleOut(BaseModel):
    """One hour of predicted water level above the datum its provider reports."""

    at: datetime
    height_m: float
    datum: str


class ConditionsSeriesIn(BaseModel):
    """The fetched hourly series a plan samples at each leg's start time.

    Both lists are required when the block is sent: a plan that says it walked a series but has only
    one of the two would silently fall back to the typed vector for the other. Times must carry a
    timezone, because the evaluator compares them with the leg times.
    """

    wind: list[WindSampleOut] = Field(min_length=1)
    current: list[CurrentSampleOut] = Field(min_length=1)

    @model_validator(mode="after")
    def _times_carry_a_zone(self) -> ConditionsSeriesIn:
        """Refuse a naive timestamp before it reaches an interpolation that cannot compare it."""
        moments = [sample.at for sample in self.wind] + [sample.at for sample in self.current]
        for at in moments:
            if at.tzinfo is None or at.utcoffset() is None:
                raise ValueError("series times must carry a timezone; times are compared in UTC")
        return self


class ProvenanceOut(BaseModel):
    """Where a series came from: source, mode, resolution, and how old the copy is."""

    source: str
    mode: str
    detail: str
    resolution_km: float | None
    retrieved_at: datetime
    model_run_at: datetime | None
    age_hours: float


class WindOut(ProvenanceOut):
    """A wind series and its provenance."""

    samples: list[WindSampleOut]


class CurrentOut(ProvenanceOut):
    """A current series blended from stations, with those stations named."""

    stations: list[str]
    samples: list[CurrentSampleOut]


class TideOut(BaseModel):
    """A predicted water-level series at one station."""

    station: str
    station_name: str
    datum: str
    provenance: ProvenanceOut
    samples: list[TideSampleOut]


class WavesOut(ProvenanceOut):
    """A model wave series: reference only, and coarse enough to miss a pass."""

    samples: list[WaveSampleOut]


class ConditionsOut(BaseModel):
    """Everything one conditions request asked for, with every reason not to trust it."""

    latitude: float
    longitude: float
    start: datetime
    end: datetime
    wind: WindOut
    current: CurrentOut
    tide: TideOut | None
    waves: WavesOut | None
    warnings: list[str]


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


class PlanIn(BaseModel):
    """A leg to plan from a posted course, one polar and the conditions it is walked with.

    `conditions` is the vector at the start, when the caller has one; left out, the API reads the
    series itself at the start and along the route (SCRUM-891), asking `model` when it is named and
    its own chain otherwise. `conditions_series`, when sent, is the fetched wind and current the
    plan samples at each leg's start instead of holding that one reading. `crossover` is optional:
    left out, the evaluator's starting table is used and the plan says so through the sails it
    names. `starts_at` must carry a timezone — every time in the plan follows from it.
    """

    course_id: int
    boat_id: int
    polar_set_id: int
    starts_at: datetime
    conditions: ConditionsIn | None = None
    # The wind model to ask. Left out, the planner asks HRRR and then GFS, as the readout does.
    model: str | None = None
    conditions_source: ConditionsSourceIn | None = None
    conditions_series: ConditionsSeriesIn | None = None
    crossover: list[SailRuleIn] | None = Field(default=None, min_length=1)
    step_seconds: float = Field(default=5.0, gt=0, le=3600)
    change_margin: float = Field(default=0.02, ge=0, lt=1)
    # One body, one evaluation: the same request either walks the marks or solves the legs
    # between them (SCRUM-665), so the screen, the GPX and the CSV cannot disagree.
    route: bool = False

    @model_validator(mode="after")
    def _series_needs_a_source(self) -> PlanIn:
        """A series with no provenance is the hand-entered case the sheet must not mislabel."""
        if self.conditions_series is not None and self.conditions_source is None:
            raise ValueError("conditions_series must travel with conditions_source")
        return self


class SavedTrackPointOut(BaseModel):
    """One point of a routed leg's solved line."""

    model_config = ConfigDict(from_attributes=True)

    latitude: float
    longitude: float
    arrived_at: datetime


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


class PlanOut(BaseModel):
    """A whole schedule, its totals, and every reason a reader should not trust a number."""

    model_config = ConfigDict(from_attributes=True)

    course_kind: str
    legs: list[PlanLegOut]
    distance_nm: float
    duration_seconds: float
    arrived_at: datetime
    warnings: list[str]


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
    course_kind: str
    legs: int
    distance_nm: float
    duration_seconds: float
    arrived_at: datetime
    warnings: int


class SavedPlanLegOut(PlanLegOut):
    """A saved leg: the numbers it froze, and the line a routed leg was sailed along."""


class SavedPlanDocument(BaseModel):
    """A saved plan's schedule, read back as it was written."""

    course_kind: str
    legs: list[SavedPlanLegOut]
    distance_nm: float
    duration_seconds: float
    arrived_at: datetime
    warnings: list[str]


class SavedPlanOut(BaseModel):
    """A saved plan: the schedule it froze, and the inputs it was computed from."""

    id: int
    leg_id: int
    name: str
    created_at: datetime
    plan: SavedPlanDocument
    inputs: dict[str, Any]


class MarkIn(BaseModel):
    """A rounding mark, with the side to leave it on when the documents say so.

    `place_id` is the library place the crew captured the position from, when they captured one.
    Left out, the mark is the crew's own point for this race and nothing is written to the library.
    """

    name: str = Field(min_length=1, max_length=120)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    rounding: Literal["port", "starboard", "none"] | None = None
    position: int = Field(default=0, ge=0)
    place_id: int | None = None


class MarkOut(MarkIn):
    """A stored mark, with the document's own words for it when it was imported."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    source_quote: str | None = None


class CourseIn(BaseModel):
    """A course for one leg: the published one, or the one the crew verified."""

    kind: Literal["official", "verified"]
    source_quote: str | None = Field(default=None, max_length=480)
    marks: list[MarkIn] = Field(min_length=1)


class CourseOut(BaseModel):
    """A stored course, with its audit version and when it was stored."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    leg_id: int
    kind: str
    source_quote: str | None
    version: int
    created_at: datetime
    marks: list[MarkOut]


class UnplaceableIn(BaseModel):
    """A mark the documents name that the crew could not find on the chart, and why."""

    name: str = Field(min_length=1, max_length=120)
    reason: str = Field(min_length=1, max_length=480)


class CourseConfirmIn(BaseModel):
    """The crew's confirmed marks: every one placed and rounded, or declared unplaceable.

    The server checks the two lists together against the marks the imported document names, so a
    mark cannot disappear between the import and the confirmation.
    """

    marks: list[MarkIn] = Field(min_length=2)
    unplaceable: list[UnplaceableIn] = Field(default_factory=list)


class PlaceIn(BaseModel):
    """A chart position the crew captured, typed as the chart prints it.

    `position` is one string in either notation (`48.5932, -122.9841` or `48 35.42 N 122 59.11 W`)
    and is parsed by `app.coordinates`; the split into numbers is the server's job so the screen
    and the stored place cannot disagree about what was typed.
    """

    venue: str = Field(min_length=1, max_length=120)
    name: str = Field(min_length=1, max_length=120)
    position: str = Field(min_length=1, max_length=80)
    kind: Literal[
        "buoy",
        "can",
        "light",
        "headland",
        "bridge",
        "dock",
        "gate centre",
        "start-line end",
        "finish-line end",
        "other",
    ] = "other"
    method: Literal["click", "coordinate"] = "coordinate"
    zoom: float | None = Field(default=None, ge=0, le=24)
    captured_by: str = Field(default="crew", max_length=120)
    aliases: list[str] = Field(default_factory=list, max_length=12)
    code: str | None = Field(default=None, min_length=1, max_length=8)


class PlacePatch(BaseModel):
    """A correction to a saved place: the library changes, so every race using it does too."""

    name: str | None = Field(default=None, min_length=1, max_length=120)
    position: str | None = Field(default=None, min_length=1, max_length=80)
    kind: (
        Literal[
            "buoy",
            "can",
            "light",
            "headland",
            "bridge",
            "dock",
            "gate centre",
            "start-line end",
            "finish-line end",
            "other",
        ]
        | None
    ) = None
    aliases: list[str] | None = Field(default=None, max_length=12)
    captured_by: str | None = Field(default=None, max_length=120)
    zoom: float | None = Field(default=None, ge=0, le=24)


class PlaceOut(BaseModel):
    """A saved place, with both notations and the precision its capture implies."""

    id: int
    venue: str
    name: str
    code: str
    latitude: float
    longitude: float
    kind: str
    status: str
    method: str
    zoom: float | None
    precision_m: float | None
    needs_review: bool
    captured_by: str
    captured_at: datetime
    aliases: list[str]
    coordinate_decimal: str
    coordinate_minutes: str


class PlaceLookupOut(BaseModel):
    """A place the lookup found: its name, where it is, and the point the chart moves to.

    Nothing here is stored. The bar's field looks a place up; the library keeps only what a crew
    captured for a course (SCRUM-954).
    """

    name: str
    region: str
    country: str
    latitude: float
    longitude: float


class ImportedMarkOut(BaseModel):
    """One mark the document names, placed or not, with the words that named it."""

    name: str
    latitude: float | None
    longitude: float | None
    rounding: Literal["port", "starboard", "none"] | None
    source_quote: str


class CourseImportOut(BaseModel):
    """An imported course: every mark it names, what could not be placed, and what to check."""

    course: CourseOut
    marks: list[ImportedMarkOut]
    unplaced: list[str]
    checks: list[str]


class LegIn(BaseModel):
    """One leg of an event; the number is the order it is sailed in."""

    number: int = Field(ge=1)
    name: str = Field(min_length=1, max_length=120)
    starts_at: datetime | None = None


class LegOut(BaseModel):
    """A stored leg."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    number: int
    name: str
    starts_at: datetime | None


class EventIn(BaseModel):
    """A race weekend with its legs; the zone is the one its times are displayed in."""

    name: str = Field(min_length=1, max_length=160)
    starts_on: date
    time_zone: str = Field(min_length=1, max_length=64)
    legs: list[LegIn] = Field(min_length=1)


class EventOut(BaseModel):
    """A stored event and its legs, in order."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    starts_on: date
    time_zone: str
    legs: list[LegOut]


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
    """A leg to route: a confirmed course, one polar, and the conditions to search in.

    `conditions` is the reading at the gun; `conditions_series`, when sent, is the fetched series
    the router samples at each step instead. The search settings are the caller's because the grid
    is the answer's resolution: a coarser cell is a faster answer to a different question, and the
    route says which one it gave. `change_margin` is the crossover table's change penalty, so the
    sail a leg is given cannot flap between two rules a hundredth of a knot apart.
    """

    course_id: int
    boat_id: int
    polar_set_id: int
    starts_at: datetime
    conditions: ConditionsIn
    conditions_source: ConditionsSourceIn | None = None
    conditions_series: ConditionsSeriesIn | None = None
    step_seconds: float = Field(default=120.0, gt=0, le=3600)
    heading_step_deg: float = Field(default=15.0, gt=0, le=90)
    max_turn_deg: float = Field(default=90.0, ge=0, le=180)
    cell_nm: float = Field(default=0.1, gt=0, le=5)
    max_steps: int = Field(default=600, ge=1, le=10000)
    change_margin: float = Field(default=0.02, ge=0, lt=1)
    name: str | None = Field(default=None, max_length=120)

    @model_validator(mode="after")
    def _series_needs_a_source(self) -> RouteIn:
        """A series with no provenance is the hand-entered case the screen must not mislabel."""
        if self.conditions_series is not None and self.conditions_source is None:
            raise ValueError("conditions_series must travel with conditions_source")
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

    `from_waypoint`/`to_waypoint` are the `WP01..WPn` labels of the course in order, the same ones
    the map, the plan's GPX and the CSV use, so a leg cannot be named one way on screen and another
    way in the file. `points` keep the reading that put each position there.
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

    course_kind: str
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
