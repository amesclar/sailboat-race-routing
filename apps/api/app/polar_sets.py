"""Polar tables as the routers store them (SCRUM-993).

A posted file becomes cells, a hull carries one table, and a boat writes through to its hull's
table. Shared by the boat and the polar routes, so the two cannot disagree about what a table
is.
"""

from __future__ import annotations

import base64
import binascii

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.boat_types import (
    cells_of,
    hull_for,
    same_cells,
    stored_type,
    table_of,
)
from app.models import (
    BoatProfile,
    BoatType,
    PolarPoint,
    PolarSet,
)
from app.polars import (
    PolarImportError,
    PolarTable,
    parse_grid,
    parse_workbook,
)
from app.schemas import (
    BoatTypeIn,
    PolarImportIn,
)


def parsed_cells(payload: PolarImportIn | BoatTypeIn) -> list[tuple[float, float, float]]:
    """Read a posted polar file, refusing a malformed one with the cell that is wrong.

    One reader for a boat's table and a type's default, so the two cannot disagree about what a
    table is (SCRUM-951).
    """
    if payload.data is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "no polar data was posted")
    try:
        if payload.format == "xlsx":
            cells = parse_workbook(
                base64.b64decode(payload.data, validate=True),
                header_row=payload.header_row,
                twa_column=payload.twa_column,
            )
        else:
            cells = parse_grid(
                payload.data, header_row=payload.header_row, twa_column=payload.twa_column
            )
        # Building the table here validates the grid as rectangular before anything is stored.
        PolarTable.from_points(cells)
    except (PolarImportError, binascii.Error) as error:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(error)) from error
    return cells


def hull_of(session: Session, type_id: int) -> BoatType:
    """The stored hull, refused by id when no crew added it."""
    boat_type = session.get(BoatType, type_id)
    if boat_type is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"boat type {type_id} not found")
    return boat_type


def assign_table(session: Session, hull: BoatType, polar_set_id: int) -> PolarSet:
    """Make an existing polar table the hull's one table (SCRUM-1363).

    The polar moves to this hull from whichever hull held it before. A different table the hull
    held before is removed: a hull carries one table, and the crew chose another.
    """
    polar = session.get(PolarSet, polar_set_id)
    if polar is None:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, f"polar set {polar_set_id} not found"
        )
    current = table_of(hull)
    if current is not None and current.id != polar.id:
        session.delete(current)
        session.flush()
        # Drop the deleted row from the loaded collection, so the next read sees only the new table.
        session.expire(hull, ["polar_sets"])
    polar.boat_type = hull
    session.flush()
    return polar


def write_table(
    session: Session,
    hull: BoatType,
    name: str,
    source: str,
    confidence: str,
    cells: list[tuple[float, float, float]],
) -> PolarSet:
    """Write a table on a hull: one hull carries one, so a second upload replaces the first."""
    table = table_of(hull)
    if table is None:
        table = PolarSet(name=name, source=source, confidence=confidence, points=[])
        hull.polar_sets.append(table)
        session.flush()
    else:
        table.name = name
        table.source = source
        table.confidence = confidence
        table.version += 1
        # Cleared before the new rows arrive: a cell keeps its angle and wind speed, so the
        # table's unique key would otherwise refuse the replacement it is meant to allow.
        table.points.clear()
        session.flush()
    table.points = [
        PolarPoint(twa_deg=twa, tws_knots=tws, speed_knots=speed) for twa, tws, speed in cells
    ]
    session.flush()
    return table


def store_on_hull(
    session: Session,
    boat: BoatProfile,
    name: str,
    source: str,
    confidence: str,
    cells: list[tuple[float, float, float]],
) -> PolarSet:
    """Store a table uploaded from a boat on the hull that table belongs to (SCRUM-973).

    The rule the crew asked for: a hull with no table takes the first one, so that boat's numbers
    are the class's. A table equal to the hull's is stored once, not twice. A table that differs
    is this boat's own numbers, so the boat becomes its own hull named `<Type> (boat name)` and
    the crew can rename it. A stored plan keeps the table it froze.
    """
    hull = hull_for(session, boat)
    if hull is not None:
        table = table_of(hull)
        if table is not None and same_cells(cells, cells_of(table)):
            return table
        if table is not None:
            own = f"{boat.type} ({boat.name})"
            other = stored_type(session, own)
            if other is None:
                other = BoatType(
                    name=own,
                    loa_m=hull.loa_m,
                    beam_m=hull.beam_m,
                    draft_m=hull.draft_m,
                    source=f"{boat.name}'s own table, uploaded from boat {boat.id}",
                )
                session.add(other)
                session.flush()
            hull = other
            boat.type = own
            boat.boat_type_id = hull.id
            boat.version += 1
    else:
        hull = BoatType(
            name=boat.type,
            loa_m=None,
            beam_m=None,
            draft_m=None,
            source=f"the first table uploaded from {boat.name}",
        )
        session.add(hull)
        session.flush()
        boat.boat_type_id = hull.id
    return write_table(session, hull, name, source, confidence, cells)
