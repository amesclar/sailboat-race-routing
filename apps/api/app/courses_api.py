"""Courses: create, import, confirm, list and delete (SCRUM-993)."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.dependencies import SessionDep, leg_or_404
from app.intake import IntakeRefusal, SiNorDocument, SiNorImport, draft
from app.models import (
    Course,
    CourseIntake,
    CourseUnplaceable,
    Mark,
    MarkNote,
    MarkPlace,
    MarkSource,
    Place,
    Run,
)
from app.planning import pins_course
from app.schemas import (
    CourseConfirmIn,
    CourseImportOut,
    CourseIn,
    CourseOut,
    ImportedMarkOut,
)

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
    """Add a course to a leg: the published one, or the one the crew confirmed on the map."""
    leg = leg_or_404(session, leg_id)
    course = Course(kind=payload.kind, source_quote=payload.source_quote)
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


@router.post(
    "/legs/{leg_id}/courses/import",
    response_model=CourseImportOut,
    status_code=status.HTTP_201_CREATED,
)
def import_course(leg_id: int, payload: SiNorImport, session: SessionDep) -> CourseImportOut:
    """Import one course from the SI/NOR contract, refusing anything that cannot be trusted.

    The published course is stored as `official` and the document verbatim beside it; a plan may
    not use it until `confirm` has turned the crew's placed marks into a `verified` course.
    """
    leg = leg_or_404(session, leg_id)
    try:
        checked = draft(payload.document, payload.course_id)
    except IntakeRefusal as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)) from error
    course = Course(kind="official", source_quote=checked.course.description or None)
    for mark in checked.marks:
        stored = Mark(
            name=mark.name,
            latitude=mark.latitude,
            longitude=mark.longitude,
            rounding=mark.rounding,
            position=mark.position,
        )
        if mark.source_quote:
            stored.source = MarkSource(quote=mark.source_quote)
        course.marks.append(stored)
    leg.courses.append(course)
    session.add(
        CourseIntake(
            course=course,
            course_ref=checked.course.id,
            document=payload.document.model_dump(mode="json"),
        )
    )
    session.flush()
    # Every mark the document names travels back, placed or not: the workspace shows each quote
    # beside its row, and an unplaced mark's quote is how the crew finds it on the chart.
    named = sorted(checked.course.legs, key=lambda leg: leg.order)
    return CourseImportOut(
        course=CourseOut.model_validate(course),
        marks=[
            ImportedMarkOut(
                name=leg.mark.strip(),
                latitude=leg.lat,
                longitude=leg.lon,
                rounding=leg.rounding,
                source_quote=leg.source,
            )
            for leg in named
        ],
        unplaced=checked.unplaced,
        checks=checked.checks,
    )


def _intake_named(session: Session, course_id: int) -> dict[str, tuple[str, str]]:
    """The marks the imported document names: casefolded name -> (printed name, quote).

    This is the list the confirmation is checked against. It comes from the stored document, not
    from the course's mark rows, because an unplaced mark has no row at all.
    """
    row = session.scalar(select(CourseIntake).where(CourseIntake.course_id == course_id))
    if row is None:
        return {}
    document = SiNorDocument.model_validate(row.document)
    # The reference was chosen from this document when it was imported, so it is there.
    chosen = next(item for item in document.courses if item.id == row.course_ref)
    return {leg.mark.strip().casefold(): (leg.mark.strip(), leg.source) for leg in chosen.legs}


@router.post(
    "/courses/{course_id}/confirm", response_model=CourseOut, status_code=status.HTTP_201_CREATED
)
def confirm_course(course_id: int, payload: CourseConfirmIn, session: SessionDep) -> Course:
    """Turn an imported course into the crew's verified one, with every mark placed and rounded.

    The confirmed course is a new version, never an edit of the import: the audit trail is the
    version history, and the source document stays as it was received.
    """
    course = session.get(Course, course_id)
    if course is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"course {course_id} not found")
    if course.kind != "official":
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"course {course.id} is already {course.kind}; only an imported course is confirmed",
        )
    named = _intake_named(session, course.id)
    seen: set[str] = set()
    places: dict[int, Place] = {}
    for index, mark in enumerate(payload.marks):
        name = mark.name.strip()
        if not name:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT, f"marks[{index}].name: a mark needs a name"
            )
        if name.casefold() in seen:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT,
                f"marks[{index}].name: mark '{name}' appears more than once",
            )
        seen.add(name.casefold())
        if mark.rounding is None:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT,
                f"marks[{index}].rounding: mark '{name}' has no rounding side; resolve it before "
                "confirming",
            )
        if mark.place_id is not None and mark.place_id not in places:
            place = session.get(Place, mark.place_id)
            if place is None:
                raise HTTPException(
                    status.HTTP_404_NOT_FOUND,
                    f"marks[{index}].place_id: place {mark.place_id} not found",
                )
            places[mark.place_id] = place

    # The gate: every mark the document names is either placed or written down as unplaceable.
    # Without this a course could be confirmed with a mark silently missing, which is the guess
    # this workspace exists to prevent.
    for index, item in enumerate(payload.unplaceable):
        name = item.name.strip()
        key = name.casefold()
        if key not in named:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT,
                f"unplaceable[{index}].name: '{name}' is not a mark this document names",
            )
        if key in seen:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT,
                f"unplaceable[{index}].name: '{name}' is also placed; a mark is one or the other",
            )
        if not item.reason.strip():
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT,
                f"unplaceable[{index}].reason: say why '{name}' could not be placed",
            )
        seen.add(key)
    missing = [printed for key, (printed, _) in named.items() if key not in seen]
    if missing:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "these marks are neither placed nor declared unplaceable: "
            + ", ".join(sorted(missing)),
        )

    confirmed = Course(
        kind="verified", source_quote=course.source_quote, version=course.version + 1
    )
    links: list[tuple[Mark, Place, bool]] = []
    for position, mark in enumerate(payload.marks):
        stored = Mark(
            name=mark.name.strip(),
            latitude=mark.latitude,
            longitude=mark.longitude,
            rounding=mark.rounding,
            role=mark.role,
            position=position,
        )
        quote = named.get(mark.name.strip().casefold(), ("", ""))[1]
        if quote:
            stored.source = MarkSource(quote=quote)
        _with_note(stored, mark.note)
        place = places.get(mark.place_id) if mark.place_id is not None else None
        if place is not None:
            # The library keeps its position; the mark records that this race moved it, if it did.
            links.append(
                (
                    stored,
                    place,
                    round(place.latitude, 6) != round(mark.latitude, 6)
                    or round(place.longitude, 6) != round(mark.longitude, 6),
                )
            )
        confirmed.marks.append(stored)
    for item in payload.unplaceable:
        confirmed.unplaceable.append(
            CourseUnplaceable(name=item.name.strip(), reason=item.reason.strip())
        )
    course.leg.courses.append(confirmed)
    # Added once the course is in the session, so the link is written with its mark and place.
    for mark_row, place_row, override in links:
        session.add(MarkPlace(mark=mark_row, place=place_row, override=override))
    source = session.scalar(select(CourseIntake).where(CourseIntake.course_id == course.id))
    if source is not None:
        session.add(
            CourseIntake(course=confirmed, course_ref=source.course_ref, document=source.document)
        )
    session.flush()
    return confirmed


@router.get("/legs/{leg_id}/courses", response_model=list[CourseOut])
def list_courses(leg_id: int, session: SessionDep) -> list[Course]:
    """The courses of one leg, published and verified alike."""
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
