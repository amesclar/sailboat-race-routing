"""The course, its marks, the places they name and the events they belong to (SCRUM-999)."""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

MarkRole = Literal["round", "start", "finish", "log"]


class MarkIn(BaseModel):
    """A course mark, with its role and the side to leave it on when the documents say so.

    `role` is `round`, `start`, `finish` or `log` (SCRUM-1420). Only a `round` mark carries a
    rounding side; for the other roles `rounding` is empty.
    `note` is the crew's own words about the mark (SCRUM-758): a GPX comment, "leave to port",
    "tide rips here". It is prose for a person and steers nothing; the side a note names is the
    mark's `rounding`, set by the import or the dialog.
    `place_id` is the library place the crew captured the position from, when they captured one.
    Left out, the mark is the crew's own point for this race and nothing is written to the library.
    """

    name: str = Field(min_length=1, max_length=120)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    rounding: Literal["port", "starboard", "none"] | None = None
    role: MarkRole = "round"
    note: str | None = Field(default=None, max_length=480)
    position: int = Field(default=0, ge=0)
    place_id: int | None = None

    @model_validator(mode="after")
    def _side_only_for_round(self) -> MarkIn:
        """A start, finish or log mark is not rounded: its rounding is empty (SCRUM-1420)."""
        if self.role != "round":
            if self.rounding in ("port", "starboard"):
                raise ValueError(
                    f"mark '{self.name}': a {self.role} mark is not rounded; leave rounding empty"
                )
            self.rounding = None
        return self


class MarkOut(MarkIn):
    """A stored mark, with the document's own words for it when it was imported, and its note."""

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
