"""The request dependency and the lookups the routers share (SCRUM-993).

One transaction per request, and one refusal per named object: a boat, a leg, a run, a saved
plan, a sail, a course of the leg, or the table of the boat's hull. The 404 and 409 sentences
live here once, so two routers cannot answer differently about the same missing object.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.boat_types import (
    hull_for,
    table_of,
)
from app.db import session_scope
from app.evaluate import (
    Conditions,
)
from app.exports import format_time
from app.models import (
    BoatProfile,
    Course,
    Leg,
    PolarSet,
    Run,
    Sail,
    SavedPlan,
)
from app.schemas import (
    ConditionsIn,
    ConditionsSeriesIn,
    ConditionsSourceIn,
)
from app.weather import (
    ConditionsSeries,
    CurrentSample,
    WindSample,
    conditions_series,
)


def get_session(request: Request) -> Iterator[Session]:
    """One transaction per request: commit when the handler returns, roll back when it raises."""
    with session_scope(request.app.state.session_factory) as session:
        yield session


SessionDep = Annotated[Session, Depends(get_session)]


def boat_or_404(session: Session, boat_id: int) -> BoatProfile:
    boat = session.get(BoatProfile, boat_id)
    if boat is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"boat {boat_id} not found")
    return boat


def leg_or_404(session: Session, leg_id: int) -> Leg:
    leg = session.get(Leg, leg_id)
    if leg is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"leg {leg_id} not found")
    return leg


def run_or_404(session: Session, run_id: int) -> Run:
    run = session.get(Run, run_id)
    if run is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"run {run_id} not found")
    return run


def saved_plan_or_404(session: Session, saved_id: int) -> SavedPlan:
    saved = session.get(SavedPlan, saved_id)
    if saved is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"saved plan {saved_id} not found")
    return saved


def sail_on_boat(boat: BoatProfile, sail_id: int) -> Sail:
    for sail in boat.sails:
        if sail.id == sail_id:
            return sail
    raise HTTPException(status.HTTP_404_NOT_FOUND, f"sail {sail_id} is not on boat {boat.id}")


def course_for_leg(session: Session, course_id: int, leg: Leg) -> Course:
    course = session.get(Course, course_id)
    if course is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"course {course_id} not found")
    if course.leg_id != leg.id:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"course {course.id} does not belong to leg {leg.id}",
        )
    return course


def polars_for_boat(session: Session, polar_set_id: int, boat: BoatProfile) -> PolarSet:
    """The table a run names, refused unless it is the table of the boat's hull (SCRUM-973).

    A hull with no table cannot be planned at all (SCRUM-1092): that refusal names the type and the
    boat, so a crew reads which hull needs a table rather than a mismatch about a table they never
    had. The mismatch sentence below stays for the hull that does have a table.
    """
    polars = session.get(PolarSet, polar_set_id)
    if polars is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"polar set {polar_set_id} not found")
    hull = hull_for(session, boat)
    type_name = hull.name if hull is not None else boat.type
    if hull is None or table_of(hull) is None:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"The type {type_name} has no polar, so {boat.name} cannot be planned: load a table "
            "for the type in Boat and polar, or choose a boat of a type that has one.",
        )
    if polars.boat_type_id != hull.id:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"polar set {polars.id} is not the table of boat {boat.id}'s hull {type_name}",
        )
    return polars


def conditions_note(source: ConditionsSourceIn | None, per_leg: bool = False) -> str | None:
    """One sentence naming a plan's fetched conditions, or nothing when they were typed."""
    if source is None:
        return None
    resolution = f", {source.resolution_km:g} km" if source.resolution_km else ""
    detail = f" {source.detail}" if source.detail else ""
    sampling = " Each leg is sampled from the series at its own start time." if per_leg else ""
    # The data date is the model's own run or data time, not when we asked (SCRUM-1106). When the
    # source publishes neither, the plan says so instead of passing the retrieval time off as one.
    data_date = (
        f" Its data date is {format_time(source.model_run_at)}."
        if source.model_run_at is not None
        else " The model gives no data date."
    )
    return (
        f"conditions: {source.source} ({source.mode}{resolution}), retrieved "
        f"{format_time(source.retrieved_at)}.{data_date}{detail}{sampling}"
    )


def conditions_for(
    conditions: ConditionsIn, posted: ConditionsSeriesIn | None
) -> Conditions | ConditionsSeries:
    """One typed vector, or the posted series rebuilt into the type the evaluator and router walk.

    The plan and the route both take their conditions this way, so a series the client fetched
    cannot be sampled one way on the schedule and another way on the line beside it.
    """
    if posted is None:
        return Conditions(**conditions.model_dump())
    return conditions_series(
        [
            WindSample(at=sample.at, from_deg=sample.from_deg, knots=sample.knots)
            for sample in posted.wind
        ],
        [
            CurrentSample(at=sample.at, set_deg=sample.set_deg, drift_knots=sample.drift_knots)
            for sample in posted.current
        ],
    )
