"""The JSON the API accepts and returns.

The models are the contract: a field the client sends that is not here is ignored by pydantic's
defaults only where the router says so, and a value that cannot be stored (an empty name, a leg
numbered zero, a course kind that is neither official nor verified) is refused before any write.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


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
    loa_m: float | None = None
    beam_m: float | None = None
    draft_m: float | None = None


class BoatPatch(BaseModel):
    """The fields a boat edit may change; anything left out is untouched."""

    name: str | None = Field(default=None, min_length=1, max_length=120)
    loa_m: float | None = None
    beam_m: float | None = None
    draft_m: float | None = None


class BoatOut(BaseModel):
    """A boat and its inventory, with the version a run pins."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    loa_m: float | None
    beam_m: float | None
    draft_m: float | None
    version: int
    sails: list[SailOut]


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
    source: str = Field(min_length=1, max_length=240)
    confidence: Literal["measured", "estimated", "generic"]
    points: list[PolarPointIn] = Field(min_length=1)


class PolarSetOut(BaseModel):
    """A stored performance table."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    boat_profile_id: int
    name: str
    source: str
    confidence: str
    version: int
    points: list[PolarPointOut]


class MarkIn(BaseModel):
    """A rounding mark, with the side to leave it on when the documents say so."""

    name: str = Field(min_length=1, max_length=120)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    rounding: Literal["port", "starboard"] | None = None
    position: int = Field(default=0, ge=0)


class MarkOut(MarkIn):
    """A stored mark."""

    model_config = ConfigDict(from_attributes=True)

    id: int


class CourseIn(BaseModel):
    """A course for one leg: the published one, or the one the crew verified."""

    kind: Literal["official", "verified"]
    source_quote: str | None = Field(default=None, max_length=480)
    marks: list[MarkIn] = Field(min_length=1)


class CourseOut(BaseModel):
    """A stored course, with its audit version."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    leg_id: int
    kind: str
    source_quote: str | None
    version: int
    marks: list[MarkOut]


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
