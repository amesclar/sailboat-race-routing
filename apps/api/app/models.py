"""The domain objects a race plan is built from.

`Event -> Leg -> Run` is the spine (ADR 0001, answer 2: one plan per leg). A run belongs to one
leg, and it pins the values it was planned from as a snapshot, so editing a boat profile or a
course afterwards changes the next run and never the saved one. Times are stored in UTC; the
event carries the zone its times are displayed in.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import UTC, date, datetime
from typing import TYPE_CHECKING, Any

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

if TYPE_CHECKING:
    from app.evaluate import Conditions
    from app.isochrone import Route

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


class BoatProfile(Base):
    """One boat: its dimensions, its sail inventory and the polar sets measured for it."""

    __tablename__ = "boat_profiles"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    loa_m: Mapped[float | None] = mapped_column(Float, default=None)
    beam_m: Mapped[float | None] = mapped_column(Float, default=None)
    draft_m: Mapped[float | None] = mapped_column(Float, default=None)
    version: Mapped[int] = mapped_column(default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    sails: Mapped[list[Sail]] = relationship(
        back_populates="boat", cascade="all, delete-orphan", order_by="Sail.position"
    )
    polar_sets: Mapped[list[PolarSet]] = relationship(
        back_populates="boat", cascade="all, delete-orphan"
    )

    @classmethod
    def create(
        cls,
        name: str,
        *,
        loa_m: float | None = None,
        beam_m: float | None = None,
        draft_m: float | None = None,
    ) -> BoatProfile:
        """A new profile starts with the default sail inventory, which the crew may edit."""
        profile = cls(name=name, loa_m=loa_m, beam_m=beam_m, draft_m=draft_m)
        profile.sails = [
            Sail(name=sail, position=index) for index, sail in enumerate(SAIL_DEFAULTS)
        ]
        return profile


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
    """A boat's performance table, labelled with where it came from and how much to trust it."""

    __tablename__ = "polar_sets"

    id: Mapped[int] = mapped_column(primary_key=True)
    boat_profile_id: Mapped[int] = mapped_column(ForeignKey("boat_profiles.id"))
    name: Mapped[str] = mapped_column(String(120))
    source: Mapped[str] = mapped_column(String(240))
    confidence: Mapped[str] = mapped_column(String(40))
    imported_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    version: Mapped[int] = mapped_column(default=1)

    boat: Mapped[BoatProfile] = relationship(back_populates="polar_sets")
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


class Course(Base):
    """A leg's course, kept twice over: as the documents publish it and as the crew verified it.

    The optimised route is a third object and lives elsewhere; a run never overwrites either of
    these. `updated_at` is the audit trail: the source documents themselves are never mutated.
    """

    __tablename__ = "courses"

    id: Mapped[int] = mapped_column(primary_key=True)
    leg_id: Mapped[int] = mapped_column(ForeignKey("legs.id"))
    kind: Mapped[str] = mapped_column(String(20))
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
    """A rounding mark: where it is, which side to leave it on, and the words that said so."""

    __tablename__ = "marks"

    id: Mapped[int] = mapped_column(primary_key=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id"))
    name: Mapped[str] = mapped_column(String(120))
    latitude: Mapped[float] = mapped_column(Float)
    longitude: Mapped[float] = mapped_column(Float)
    rounding: Mapped[str | None] = mapped_column(String(20), default=None)
    position: Mapped[int] = mapped_column(default=0)

    course: Mapped[Course] = relationship(back_populates="marks")
    source: Mapped[MarkSource | None] = relationship(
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
    route: Mapped[RunRoute | None] = relationship(
        back_populates="run", cascade="all, delete-orphan", uselist=False
    )

    @classmethod
    def plan(
        cls,
        name: str,
        *,
        leg: Leg,
        boat: BoatProfile,
        polars: PolarSet,
        course: Course,
        conditions: Conditions | None = None,
        starts_at: datetime | None = None,
    ) -> Run:
        """Save a run pinned to the values it was planned from.

        `conditions` and `starts_at` are the wind and the moment a route was planned with,
        when the caller planned one. They join the pins, because a route is reproducible only
        from the vector and the hour it was walked on; the route itself the caller records.
        """
        return cls(
            name=name,
            leg=leg,
            pins=snapshot(
                boat=boat,
                polars=polars,
                course=course,
                conditions=conditions,
                starts_at=starts_at,
            ),
        )


class RunRoute(Base):
    """The path a run planned, kept beside the values it pinned.

    A separate table rather than a column on `runs`: the schema comes from these models, and the
    first change that altered a shipped table would need a migration tool. The row is the result,
    not an input — the run's `pins` hold what the route was planned from — so the two stay
    distinguishable after an import has written one back.

    The arrival is kept as the ISO text the route was planned with, like every position's,
    because SQLite has no time-zone-aware time: a time column would read back without its zone,
    and a plan that lost its zone cannot be compared with the gun.
    """

    __tablename__ = "run_routes"

    run_id: Mapped[int] = mapped_column(ForeignKey("runs.id"), primary_key=True)
    distance_nm: Mapped[float] = mapped_column(Float)
    duration_seconds: Mapped[float] = mapped_column(Float)
    arrived_at: Mapped[str] = mapped_column(String(40))
    warnings: Mapped[list[str]] = mapped_column(JSON, default=list)
    positions: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)

    run: Mapped[Run] = relationship(back_populates="route")

    @classmethod
    def of_route(cls, route: Route) -> RunRoute:
        """The row the router's answer is stored as: its path, its totals and its warnings."""
        return cls(
            distance_nm=route.distance_nm,
            duration_seconds=route.duration_seconds,
            arrived_at=route.arrived_at.isoformat(),
            warnings=list(route.warnings),
            positions=route_positions(
                (position.latitude, position.longitude, position.arrived_at)
                for position in route.positions
            ),
        )


def route_positions(
    positions: Iterable[tuple[float, float, datetime]],
) -> list[dict[str, Any]]:
    """A route's positions as the JSON the table keeps.

    The moments are ISO text because a JSON column has no time type, and a stored route must not
    depend on whichever parser reads it back.
    """
    return [
        {"latitude": latitude, "longitude": longitude, "arrived_at": arrived_at.isoformat()}
        for latitude, longitude, arrived_at in positions
    ]


def snapshot(
    *,
    boat: BoatProfile,
    polars: PolarSet,
    course: Course,
    conditions: Conditions | None = None,
    starts_at: datetime | None = None,
) -> dict[str, Any]:
    """The values a run is reproducible from: identities, versions and the numbers themselves.

    `conditions` and `starts_at` are the wind and the moment a route was planned with, when one
    was planned; a run planned without them keeps neither, because half of the pair describes
    no route.
    """
    return {
        "boat": {
            "id": boat.id,
            "name": boat.name,
            "version": boat.version,
            "loa_m": boat.loa_m,
            "beam_m": boat.beam_m,
            "draft_m": boat.draft_m,
            "sails": [sail.name for sail in boat.sails],
        },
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
            "kind": course.kind,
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
        "route": (
            {
                "starts_at": starts_at.isoformat(),
                "conditions": {
                    "wind_from_deg": conditions.wind_from_deg,
                    "wind_knots": conditions.wind_knots,
                    "current_set_deg": conditions.current_set_deg,
                    "current_drift_knots": conditions.current_drift_knots,
                },
            }
            if conditions is not None and starts_at is not None
            else None
        ),
    }
