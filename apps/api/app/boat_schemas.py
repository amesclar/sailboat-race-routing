"""The boat, its sails and its hull: what the boat routes accept and return (SCRUM-999)."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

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


class TuningFields(BaseModel):
    """The four boat tuning values, shared by the boat form and the boat patch (SCRUM-1206)."""

    adjustment_factor: float | None = Field(
        default=None,
        ge=0.5,
        le=1.5,
        allow_inf_nan=False,
        description="Boat and sail age adjustment: scales polar speed once per plan.",
    )
    change_margin: float | None = Field(
        default=None,
        ge=0,
        lt=1,
        allow_inf_nan=False,
        description="Sail-change margin, as a fraction: 0.02 is 2%.",
    )
    sail_change_penalty_seconds: int | None = Field(
        default=None, ge=0, le=600, description="Crew sail-change time in seconds."
    )
    tack_gybe_penalty_seconds: int | None = Field(
        default=None, ge=0, le=180, description="Tack/gybe time in seconds."
    )


class BoatIn(TuningFields):
    """A boat to create; its inventory starts from the default sails.

    The boat links to a stored boat type by id: dimensions live on the type only (SCRUM-1206).
    """

    name: str = Field(min_length=1, max_length=120)
    boat_type_id: int
    # The sails the boat carries, in the crew's order (SCRUM-1011). Left out, the default inventory
    # stands; an empty list is refused, because a boat with no sails cannot be planned.
    sails: list[str] | None = Field(default=None, min_length=1)


class BoatPatch(TuningFields):
    """The fields a boat edit may change; anything left out is untouched."""

    name: str | None = Field(default=None, min_length=1, max_length=120)
    boat_type_id: int | None = None
    # The whole inventory, in the crew's order (SCRUM-1011). Left out, the boat keeps its sails.
    sails: list[str] | None = Field(default=None, min_length=1)


class BoatOut(BaseModel):
    """A boat, its type link, its tuning values and its inventory, with the version a run pins."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    type: str
    boat_type_id: int | None
    adjustment_factor: float
    change_margin: float
    sail_change_penalty_seconds: int
    tack_gybe_penalty_seconds: int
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
    # Left out, the type is stored with no polar table yet (SCRUM-1206): a boat linked to it keeps
    # its no-polar message and cannot be planned until a table is loaded.
    data: str | None = Field(default=None, min_length=1)
    # An existing polar table to assign to the type instead of a file (SCRUM-1363).
    polar_set_id: int | None = Field(default=None, gt=0)
    source: str = Field(default="", max_length=60)
    header_row: int = Field(default=0, ge=0)
    twa_column: int = Field(default=0, ge=0)

    @model_validator(mode="after")
    def _one_source_of_table(self) -> BoatTypeIn:
        """A table comes from a file or from an existing polar, never both (SCRUM-1363)."""
        if self.data is not None and self.polar_set_id is not None:
            raise ValueError("give a polar file in data or a polar_set_id, not both")
        return self


class BoatTypeOut(BaseModel):
    """A stored hull, and where its default table came from."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    loa_m: float | None
    beam_m: float | None
    draft_m: float | None
    # The type's polar table, when it has one: its id and name for the picker and Boat links
    # (SCRUM-1363).
    polar_set_id: int | None
    polar_name: str | None
    source: str
    created_at: datetime
