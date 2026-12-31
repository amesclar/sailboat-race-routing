"""The weather the API returns: conditions, their provenance and the series a plan walks

(SCRUM-999).
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator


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
    # The model's own run or data time, when the source publishes one (SCRUM-1106). Absent, the
    # plan and its sheet say the model gives no data date rather than printing the retrieval time
    # as if it were the run's. A caller that sends the field absent — an older page, a saved plan
    # — is read exactly as before.
    model_run_at: datetime | None = None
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


class WindGridPointOut(BaseModel):
    """One wind point on the grid: where it is, and the hour's wind there when there is one."""

    latitude: float
    longitude: float
    from_deg: float | None
    knots: float | None


class CurrentGridPointOut(BaseModel):
    """One current point on the grid, blended from the stations near the box."""

    latitude: float
    longitude: float
    set_deg: float | None
    drift_knots: float | None


class WaveGridPointOut(BaseModel):
    """One wave point on the coarse grid, shown for reference only."""

    latitude: float
    longitude: float
    height_m: float | None
    period_s: float | None
    direction_deg: float | None


class WindGridOut(BaseModel):
    """The wind layer of the grid and its provenance; None when no model answered."""

    provenance: ProvenanceOut | None
    points: list[WindGridPointOut]


class CurrentGridOut(BaseModel):
    """The current layer of the grid, the stations blended and their provenance."""

    provenance: ProvenanceOut | None
    stations: list[str]
    points: list[CurrentGridPointOut]


class WaveGridOut(BaseModel):
    """The wave layer of the grid, on its own coarser lattice."""

    provenance: ProvenanceOut | None
    cols: int
    rows: int
    points: list[WaveGridPointOut]


class WeatherGridOut(BaseModel):
    """The weather grid over one chart box and hour: wind, current and waves together."""

    hour: datetime
    model: str
    mode: str
    cols: int
    rows: int
    wind: WindGridOut
    current: CurrentGridOut
    waves: WaveGridOut
    warnings: list[str]
