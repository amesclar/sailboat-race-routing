"""Courses: create, import, confirm, list and delete (SCRUM-993)."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Response, status
from sqlalchemy import select

from app.dependencies import SessionDep, leg_or_404
from app.models import Course, Mark, MarkNote, Run
from app.planning import pins_course
from app.schemas import CourseIn, CourseOut

router = APIRouter()


def _note_of(note: str | None) -> str | None:
    """The note as stored (SCRUM-758): trimmed, and nothing for blank text."""
    trimmed = (note or "").strip()
    return trimmed or None


def _with_note(stored: Mark, note: str | None) -> None:
    """Attach the mark's note, when it has one, in its own table beside `mark_sources`."""
    cleaned = _note_of(note)
    if cleaned is not None:
        stored.note_row = MarkNote(note=cleaned)


@router.post(
    "/legs/{leg_id}/courses", response_model=CourseOut, status_code=status.HTTP_201_CREATED
)
def create_course(leg_id: int, payload: CourseIn, session: SessionDep) -> Course:
    """Add a course to a leg: the marks the crew imported or placed on the map."""
    leg = leg_or_404(session, leg_id)
    course = Course(source_quote=payload.source_quote)
    for mark in payload.marks:
        stored = Mark(
            name=mark.name,
            latitude=mark.latitude,
            longitude=mark.longitude,
            rounding=mark.rounding,
            role=mark.role,
            position=mark.position,
        )
        _with_note(stored, mark.note)
        course.marks.append(stored)
    leg.courses.append(course)
    session.flush()
    return course


@router.get("/legs/{leg_id}/courses", response_model=list[CourseOut])
def list_courses(leg_id: int, session: SessionDep) -> list[Course]:
    """The stored courses of one leg, newest first by the list's own order."""
    leg = leg_or_404(session, leg_id)
    return list(leg.courses)


@router.delete("/courses/{course_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_course(course_id: int, session: SessionDep) -> Response:
    """Forget a stored course, unless a saved run still pins it.

    A run keeps its own snapshot of what it was planned from, so nothing would break; the refusal is
    about the record, not the arithmetic, and it names the plan so the crew can decide.
    """
    course = session.get(Course, course_id)
    if course is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "course: no course with that id")
    pinned = [
        run.name
        for run in session.scalars(select(Run).where(Run.leg_id == course.leg_id))
        if pins_course(run, course_id)
    ]
    if pinned:
        raise HTTPException(
            status.HTTP_409_CONFLICT, f'course: the saved run "{pinned[0]}" still pins it'
        )
    session.delete(course)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
