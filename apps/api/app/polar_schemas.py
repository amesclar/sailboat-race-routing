"""The polar table the plan is read from: what the polar routes accept and return (SCRUM-999)."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class PolarPointIn(BaseModel):
    """One cell of a polar table."""

    twa_deg: float = Field(ge=0, le=180)
    tws_knots: float = Field(gt=0)
    speed_knots: float = Field(ge=0)


class PolarPointOut(PolarPointIn):
    """One cell of a stored polar table."""

    model_config = ConfigDict(from_attributes=True)


class PolarSetIn(BaseModel):
    """A performance table with where it came from and how much to trust it."""

    name: str = Field(min_length=1, max_length=120)
    # An empty line is allowed and reads as "source not given" wherever the table is shown
    # (SCRUM-1040): a crew may have no provenance to give, and refusing the upload would lose it.
    source: str = Field(default="", max_length=240)
    confidence: Literal["measured", "estimated", "generic"]
    points: list[PolarPointIn] = Field(min_length=1)


class PolarTableIn(BaseModel):
    """The speeds of one polar table, as the table editor sends them (SCRUM-1363)."""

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
    # The day the table was loaded, shown beside its source (SCRUM-1040).
    imported_at: datetime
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
