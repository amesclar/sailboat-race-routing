"""The boat, its sails and its hull: what the boat routes accept and return (SCRUM-999)."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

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
    # The hull, so the list can read `J/120 - Margaret II` (SCRUM-676). Left out, it is the class.
    type: str = Field(default="J/120", min_length=1, max_length=40)
    loa_m: float | None = None
    beam_m: float | None = None
    draft_m: float | None = None
    # The sails the boat carries, in the crew's order (SCRUM-1011). Left out, the default inventory
    # stands; an empty list is refused, because a boat with no sails cannot be planned.
    sails: list[str] | None = Field(default=None, min_length=1)


class BoatPatch(BaseModel):
    """The fields a boat edit may change; anything left out is untouched."""

    name: str | None = Field(default=None, min_length=1, max_length=120)
    type: str | None = Field(default=None, min_length=1, max_length=40)
    loa_m: float | None = None
    beam_m: float | None = None
    draft_m: float | None = None
    # The whole inventory, in the crew's order (SCRUM-1011). Left out, the boat keeps its sails.
    sails: list[str] | None = Field(default=None, min_length=1)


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
