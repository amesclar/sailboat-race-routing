"""The domain objects a race plan is built from.

`Event -> Leg -> Run` is the spine (ADR 0001, answer 2: one plan per leg). A run belongs to one
leg, and it pins the values it was planned from as a snapshot, so editing a boat profile or a
course afterwards changes the next run and never the saved one. Times are stored in UTC; the
event carries the zone its times are displayed in.
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

# The editable inventory a new profile starts with: the main, four headsails and three kites.
# A crew renames, reorders, adds and deletes from here; nothing downstream assumes this order.
SAIL_DEFAULTS: tuple[str, ...] = (
    "Mainsail",
    "Genoa 1",
    "Genoa 2",
    "Genoa 3",
    "Genoa 4",
    "Spinnaker light",
    "Spinnaker medium",
    "Spinnaker heavy",
)


def utcnow() -> datetime:
    """The clock every timestamp is written with: aware, UTC, never the machine's local time."""
    return datetime.now(UTC)


class Base(DeclarativeBase):
    """The declarative base every table hangs from."""


# The hull a boat is, when nobody says otherwise: the class the polar and the dimensions are for
# (SCRUM-676). Stored with the boat so the list can read `J/120 - Margaret II`.
DEFAULT_BOAT_TYPE = "J/120"


class BoatProfile(Base):
    """One boat: its type, its tuning values, its sail inventory and the polar sets measured.

    Dimensions live on the boat type only (SCRUM-1206); a boat links to one type row, and a type
    rename shows on every boat linked to it at once. The four tuning columns are the crew's own
    numbers for this boat: two boats of one type keep their own values.
    """

    __tablename__ = "boat_profiles"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    # The type name a list reads, kept in step with the linked type on a rename (SCRUM-1206).
    type: Mapped[str] = mapped_column(String(40), default=DEFAULT_BOAT_TYPE)
    boat_type_id: Mapped[int | None] = mapped_column(ForeignKey("boat_types.id"), default=None)
    adjustment_factor: Mapped[float] = mapped_column(Float, default=1.0)
    change_margin: Mapped[float] = mapped_column(Float, default=0.02)
    sail_change_penalty_seconds: Mapped[int] = mapped_column(default=90)
    tack_gybe_penalty_seconds: Mapped[int] = mapped_column(default=15)
    version: Mapped[int] = mapped_column(default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    boat_type: Mapped[BoatType | None] = relationship()
    sails: Mapped[list[Sail]] = relationship(
        back_populates="boat", cascade="all, delete-orphan", order_by="Sail.position"
    )

    @classmethod
    def create(
        cls,
        name: str,
        *,
        boat_type_id: int | None = None,
        type_name: str = DEFAULT_BOAT_TYPE,
        adjustment_factor: float = 1.0,
        change_margin: float = 0.02,
        sail_change_penalty_seconds: int = 90,
        tack_gybe_penalty_seconds: int = 15,
    ) -> BoatProfile:
        """A new profile starts with the default sail inventory, which the crew may edit."""
        profile = cls(
            name=name,
            type=type_name,
            boat_type_id=boat_type_id,
            adjustment_factor=adjustment_factor,
            change_margin=change_margin,
            sail_change_penalty_seconds=sail_change_penalty_seconds,
            tack_gybe_penalty_seconds=tack_gybe_penalty_seconds,
        )
        profile.sails = [
            Sail(name=sail, position=index) for index, sail in enumerate(SAIL_DEFAULTS)
        ]
        return profile


class BoatType(Base):
    """A hull, with the polar table measured for it (SCRUM-951, SCRUM-973).

    The table belongs here, not to a boat: two boats of one hull read the same numbers, so an edit
    to it shows on both, and the sails stay each boat's own. A hull is a name, its measurements and
    one table; a boat names its hull by `BoatProfile.type`.
    """

    __tablename__ = "boat_types"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(40), unique=True)
    loa_m: Mapped[float | None] = mapped_column(Float, default=None)
    beam_m: Mapped[float | None] = mapped_column(Float, default=None)
    draft_m: Mapped[float | None] = mapped_column(Float, default=None)
    # Where the table came from, in the crew's words: the file it was read from.
    source: Mapped[str] = mapped_column(String(240))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    polar_sets: Mapped[list[PolarSet]] = relationship(
        back_populates="boat_type", cascade="all, delete-orphan"
    )

    @property
    def polar_set_id(self) -> int | None:
        """The id of the type's table, or None when it has none (SCRUM-1363)."""
        return self.polar_sets[0].id if self.polar_sets else None

    @property
    def polar_name(self) -> str | None:
        """The name of the type's table, or None when it has none (SCRUM-1363)."""
        return self.polar_sets[0].name if self.polar_sets else None


class Sail(Base):
    """One sail in a boat's inventory, ordered by how the crew lists it."""

    __tablename__ = "sails"
    __table_args__ = (UniqueConstraint("boat_profile_id", "name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    boat_profile_id: Mapped[int] = mapped_column(ForeignKey("boat_profiles.id"))
    name: Mapped[str] = mapped_column(String(120))
    position: Mapped[int] = mapped_column(default=0)

    boat: Mapped[BoatProfile] = relationship(back_populates="sails")


class PolarSet(Base):
    """A hull's performance table, labelled with where it came from and how much to trust it.

    One hull carries one table (SCRUM-973); a boat reads its hull's. The row names the hull, so a
    boat that keeps its own numbers is a hull too, named for the boat.
    """

    __tablename__ = "polar_sets"

    id: Mapped[int] = mapped_column(primary_key=True)
    boat_type_id: Mapped[int] = mapped_column(ForeignKey("boat_types.id"))
    name: Mapped[str] = mapped_column(String(120))
    source: Mapped[str] = mapped_column(String(240))
    confidence: Mapped[str] = mapped_column(String(40))
    imported_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    version: Mapped[int] = mapped_column(default=1)

    boat_type: Mapped[BoatType] = relationship(back_populates="polar_sets")
    points: Mapped[list[PolarPoint]] = relationship(
        back_populates="polar_set", cascade="all, delete-orphan"
    )


class PolarPoint(Base):
    """One cell of a polar table: speed made good at a true wind angle and speed."""

    __tablename__ = "polar_points"
    __table_args__ = (UniqueConstraint("polar_set_id", "twa_deg", "tws_knots"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    polar_set_id: Mapped[int] = mapped_column(ForeignKey("polar_sets.id"))
    twa_deg: Mapped[float] = mapped_column(Float)
    tws_knots: Mapped[float] = mapped_column(Float)
    speed_knots: Mapped[float] = mapped_column(Float)

    polar_set: Mapped[PolarSet] = relationship(back_populates="points")


class Event(Base):
    """A race weekend: the zone its times are shown in, and the legs it is sailed in."""

    __tablename__ = "events"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(160))
    starts_on: Mapped[date] = mapped_column(Date)
    time_zone: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    legs: Mapped[list[Leg]] = relationship(
        back_populates="event", cascade="all, delete-orphan", order_by="Leg.number"
    )


class Leg(Base):
    """One sailed leg: Round the County has two, one per day, each with its own start."""

    __tablename__ = "legs"
    __table_args__ = (UniqueConstraint("event_id", "number"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    event_id: Mapped[int] = mapped_column(ForeignKey("events.id"))
    number: Mapped[int] = mapped_column()
    name: Mapped[str] = mapped_column(String(120))
    starts_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)

    event: Mapped[Event] = relationship(back_populates="legs")
    courses: Mapped[list[Course]] = relationship(back_populates="leg", cascade="all, delete-orphan")
    runs: Mapped[list[Run]] = relationship(back_populates="leg", cascade="all, delete-orphan")
    saved_plans: Mapped[list[SavedPlan]] = relationship(
        back_populates="leg", cascade="all, delete-orphan", order_by="SavedPlan.id"
    )


class Course(Base):
    """A leg's course: the marks the crew imported or placed on the map.

    The optimised route is another object and lives elsewhere; a run never overwrites the
    course. `updated_at` is the audit trail: the source documents themselves are never mutated.
    """

    __tablename__ = "courses"

    id: Mapped[int] = mapped_column(primary_key=True)
    leg_id: Mapped[int] = mapped_column(ForeignKey("legs.id"))
    source_quote: Mapped[str | None] = mapped_column(String(480), default=None)
    version: Mapped[int] = mapped_column(default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    leg: Mapped[Leg] = relationship(back_populates="courses")
    marks: Mapped[list[Mark]] = relationship(
        back_populates="course", cascade="all, delete-orphan", order_by="Mark.position"
    )
    intakes: Mapped[list[CourseIntake]] = relationship(
        back_populates="course", cascade="all, delete-orphan"
    )
    unplaceable: Mapped[list[CourseUnplaceable]] = relationship(
        back_populates="course", cascade="all, delete-orphan"
    )


class Mark(Base):
    """A course mark: where it is, its role, which side to leave it on, and the words that said so.

    `role` is `round`, `start`, `finish` or `log` (SCRUM-1420); only a `round` mark carries a
    rounding side, and the other roles keep `rounding` empty.
    """

    __tablename__ = "marks"

    id: Mapped[int] = mapped_column(primary_key=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id"))
    name: Mapped[str] = mapped_column(String(120))
    latitude: Mapped[float] = mapped_column(Float)
    longitude: Mapped[float] = mapped_column(Float)
    rounding: Mapped[str | None] = mapped_column(String(20), default=None)
    role: Mapped[str] = mapped_column(String(20), default="round")
    position: Mapped[int] = mapped_column(default=0)

    course: Mapped[Course] = relationship(back_populates="marks")
    source: Mapped[MarkSource | None] = relationship(
        back_populates="mark", cascade="all, delete-orphan", uselist=False
    )
    note_row: Mapped[MarkNote | None] = relationship(
        back_populates="mark", cascade="all, delete-orphan", uselist=False
    )
    place_link: Mapped[MarkPlace | None] = relationship(
        back_populates="mark", cascade="all, delete-orphan", uselist=False
    )

    @property
    def source_quote(self) -> str | None:
        """The document's own words for this mark, or nothing when the crew drew it."""
        return self.source.quote if self.source is not None else None

    @property
    def note(self) -> str | None:
        """The crew's own words about this mark, or nothing when it carries none (SCRUM-758)."""
        return self.note_row.note if self.note_row is not None else None

    @property
    def place_id(self) -> int | None:
        """The library place this mark was placed from, when the crew captured one."""
        return self.place_link.place_id if self.place_link is not None else None


class MarkSource(Base):
    """The quoted SI or NOR text a mark came from; the document itself is never rewritten.

    A separate table rather than a column on `marks`: the first change that altered a shipped
    table would need a migration tool, and a quote is an optional one-to-one detail.
    """

    __tablename__ = "mark_sources"

    mark_id: Mapped[int] = mapped_column(ForeignKey("marks.id"), primary_key=True)
    quote: Mapped[str] = mapped_column(String(480))

    mark: Mapped[Mark] = relationship(back_populates="source")


class MarkNote(Base):
    """The crew's own words about a mark (SCRUM-758): a GPX comment, "leave to port", "tide rips".

    A separate table beside `mark_sources`, for the same reason: a shipped table is never altered.
    Nothing reads a note but a person; a rounding side the note names is the mark's own field, so
    a note that names no side steers nothing.
    """

    __tablename__ = "mark_notes"

    mark_id: Mapped[int] = mapped_column(ForeignKey("marks.id"), primary_key=True)
    note: Mapped[str] = mapped_column(String(480))

    mark: Mapped[Mark] = relationship(back_populates="note_row")


class Place(Base):
    """One named chart position, captured once and reused by every race at its venue.

    The position is the crew's, not the document's: `method` says how it was found (a click on the
    map, or a typed coordinate), `zoom` and `precision_m` say how exact that method made it, and
    `status` starts at `captured` because nothing captured this way is verified by anyone else.

    `code` is the short ASCII name a GPX waypoint can carry; it is unique per venue, not globally,
    because two venues can both have a "green 3".
    """

    __tablename__ = "places"
    __table_args__ = (UniqueConstraint("venue", "code"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    venue: Mapped[str] = mapped_column(String(120))
    name: Mapped[str] = mapped_column(String(120))
    code: Mapped[str] = mapped_column(String(8))
    latitude: Mapped[float] = mapped_column(Float)
    longitude: Mapped[float] = mapped_column(Float)
    kind: Mapped[str] = mapped_column(String(24))
    status: Mapped[str] = mapped_column(String(20), default="captured")
    method: Mapped[str] = mapped_column(String(20), default="coordinate")
    zoom: Mapped[float | None] = mapped_column(Float, default=None)
    precision_m: Mapped[float | None] = mapped_column(Float, default=None)
    captured_by: Mapped[str] = mapped_column(String(120), default="crew")
    captured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    aliases: Mapped[list[str]] = mapped_column(JSON, default=list)

    marks: Mapped[list[MarkPlace]] = relationship(back_populates="place")


class MarkPlace(Base):
    """The library place a verified mark was placed from, and whether this race overrode it.

    A separate table rather than a column on `marks`, for the reason `mark_sources` is separate:
    the first change that altered a shipped table would need a migration tool. `override` records
    the other half of the choice the screen offers — correct the library place, or move this mark
    for this race only — so the two cases stay distinguishable afterwards.
    """

    __tablename__ = "mark_places"

    mark_id: Mapped[int] = mapped_column(ForeignKey("marks.id"), primary_key=True)
    place_id: Mapped[int] = mapped_column(ForeignKey("places.id"))
    override: Mapped[bool] = mapped_column(Boolean, default=False)

    mark: Mapped[Mark] = relationship(back_populates="place_link")
    place: Mapped[Place] = relationship(back_populates="marks")


class CourseUnplaceable(Base):
    """A mark the documents name that the crew could not place, and why.

    The alternative to a guess. It keeps the confirmation gate honest: a mark is either placed or
    declared unplaceable with a written reason, and the course is never confirmed with a name the
    document printed and the crew silently dropped.
    """

    __tablename__ = "course_unplaceable"

    id: Mapped[int] = mapped_column(primary_key=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id"))
    name: Mapped[str] = mapped_column(String(120))
    reason: Mapped[str] = mapped_column(String(480))

    course: Mapped[Course] = relationship(back_populates="unplaceable")


class CourseIntake(Base):
    """The imported document, kept verbatim for audit beside the course it produced."""

    __tablename__ = "course_intakes"

    id: Mapped[int] = mapped_column(primary_key=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id"))
    course_ref: Mapped[str] = mapped_column(String(80))
    document: Mapped[dict[str, Any]] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    course: Mapped[Course] = relationship(back_populates="intakes")


class Run(Base):
    """A saved plan for one leg, carrying the exact values it was planned from.

    `pins` is that snapshot: boat, polar set and course as they stood when the run was saved.
    It is a copy on purpose — a profile edited afterwards changes the next run, not this one.
    """

    __tablename__ = "runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    leg_id: Mapped[int] = mapped_column(ForeignKey("legs.id"))
    name: Mapped[str] = mapped_column(String(120))
    pins: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    leg: Mapped[Leg] = relationship(back_populates="runs")

    @classmethod
    def plan(
        cls, name: str, *, leg: Leg, boat: BoatProfile, polars: PolarSet, course: Course
    ) -> Run:
        """Save a run pinned to the values it was planned from."""
        return cls(name=name, leg=leg, pins=snapshot(boat=boat, polars=polars, course=course))


class SavedPlan(Base):
    """One plan a crew saved, its numbers frozen with the inputs they were computed from.

    Two JSON documents rather than columns, for the reason `Run.pins` is JSON: a saved plan is the
    record of one evaluation, and a schema change afterwards must not rewrite it. `plan` holds the
    schedule the service returned, per-leg track points included; `inputs` holds the boat, polar
    and course snapshot, the start, the conditions vectors and their source, the margin, the step,
    whether the leg was routed, and the request body that produced it. Exporting renders `plan`.
    """

    __tablename__ = "saved_plans"

    id: Mapped[int] = mapped_column(primary_key=True)
    leg_id: Mapped[int] = mapped_column(ForeignKey("legs.id"))
    name: Mapped[str] = mapped_column(String(120))
    plan: Mapped[dict[str, Any]] = mapped_column(JSON)
    inputs: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    leg: Mapped[Leg] = relationship(back_populates="saved_plans")

    @property
    def model_note(self) -> str | None:
        """The sentence an opened plan shows when its planning model version is older."""
        from app.planning_model import mismatch_note

        return mismatch_note(int(self.inputs.get("planning_model_version", 1)))


def snapshot(
    *,
    boat: BoatProfile,
    polars: PolarSet,
    course: Course,
    tuning: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """The values a run is reproducible from: identities, versions and the numbers themselves.

    Dimensions come from the boat's type (SCRUM-1206). `tuning` is the effective set the plan was
    computed with; left out, the boat's own values are pinned.
    """
    from app.planning_model import PLANNING_MODEL_VERSION

    hull = boat.boat_type
    effective = tuning or {
        "adjustment_factor": boat.adjustment_factor,
        "change_margin": boat.change_margin,
        "sail_change_penalty_seconds": boat.sail_change_penalty_seconds,
        "tack_gybe_penalty_seconds": boat.tack_gybe_penalty_seconds,
    }
    return {
        "boat": {
            "id": boat.id,
            "name": boat.name,
            "version": boat.version,
            "boat_type_id": boat.boat_type_id,
            "type": hull.name if hull is not None else boat.type,
            # The hull's own table name, for the Show inputs rows (SCRUM-1484).
            "class_table": hull.polar_name if hull is not None else None,
            "loa_m": None if hull is None else hull.loa_m,
            "beam_m": None if hull is None else hull.beam_m,
            "draft_m": None if hull is None else hull.draft_m,
            "sails": [sail.name for sail in boat.sails],
        },
        "tuning": effective,
        "planning_model_version": PLANNING_MODEL_VERSION,
        "polars": {
            "id": polars.id,
            "name": polars.name,
            "version": polars.version,
            "source": polars.source,
            "confidence": polars.confidence,
            "points": [
                {
                    "twa_deg": point.twa_deg,
                    "tws_knots": point.tws_knots,
                    "speed_knots": point.speed_knots,
                }
                for point in polars.points
            ],
        },
        "course": {
            "id": course.id,
            "version": course.version,
            "marks": [
                {
                    "name": mark.name,
                    "latitude": mark.latitude,
                    "longitude": mark.longitude,
                    "rounding": mark.rounding,
                    "place": mark.place_link.place.code if mark.place_link is not None else None,
                }
                for mark in course.marks
            ],
        },
    }
