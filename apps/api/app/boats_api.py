"""Boat types, boats and their sails (SCRUM-993)."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Response, status
from sqlalchemy import select

from app.boat_types import (
    stored_type,
    table_of,
    table_rows,
)
from app.dependencies import SessionDep, boat_or_404, sail_on_boat
from app.models import (
    BoatProfile,
    BoatType,
    Sail,
)
from app.polar_sets import parsed_cells, write_table
from app.schemas import (
    BoatIn,
    BoatOut,
    BoatPatch,
    BoatTypeIn,
    BoatTypeOut,
    SailIn,
    SailOrder,
    SailOut,
)

router = APIRouter()


@router.get("/boat-types", response_model=list[BoatTypeOut])
def list_boat_types(session: SessionDep) -> list[BoatType]:
    """Every hull a crew added, oldest first (SCRUM-951)."""
    return list(session.scalars(select(BoatType).order_by(BoatType.id)))


@router.post("/boat-types", response_model=BoatTypeOut, status_code=status.HTTP_201_CREATED)
def create_boat_type(payload: BoatTypeIn, session: SessionDep) -> BoatType:
    """Add a hull and the table every boat of it starts from (SCRUM-951).

    The table is read and checked before anything is written, so a file that does not parse leaves
    no half-made type behind. A name already stored is refused rather than shadowed.
    """
    name = " ".join(payload.name.split())
    clash = stored_type(session, name)
    if clash is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, f"the type {clash.name} is already stored")
    boat_type = BoatType(
        name=name,
        loa_m=payload.loa_m,
        beam_m=payload.beam_m,
        draft_m=payload.draft_m,
        source=payload.source.strip() or f"{payload.format.upper()} upload through the JSON API",
    )
    session.add(boat_type)
    session.flush()
    boat_type.polar_sets.append(
        table_rows(parsed_cells(payload), f"{name} polar", boat_type.source, "generic")
    )
    session.flush()
    return boat_type


@router.put("/boat-types/{type_id}", response_model=BoatTypeOut)
def update_boat_type(type_id: int, payload: BoatTypeIn, session: SessionDep) -> BoatType:
    """Replace a type's table and dimensions; the boats already saved keep their copy."""
    boat_type = session.get(BoatType, type_id)
    if boat_type is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"boat type {type_id} not found")
    name = " ".join(payload.name.split())
    clash = stored_type(session, name)
    if clash is not None and clash.id != boat_type.id:
        raise HTTPException(status.HTTP_409_CONFLICT, f"the type {clash.name} is already stored")
    # Parsed before the fields are touched: a refused table leaves the stored type as it was.
    cells = parsed_cells(payload)
    boat_type.name = name
    boat_type.loa_m = payload.loa_m
    boat_type.beam_m = payload.beam_m
    boat_type.draft_m = payload.draft_m
    boat_type.source = (
        payload.source.strip() or f"{payload.format.upper()} upload through the JSON API"
    )
    table = table_of(boat_type)
    write_table(
        session,
        boat_type,
        f"{name} polar",
        boat_type.source,
        table.confidence if table is not None else "generic",
        cells,
    )
    return boat_type


@router.post("/boats", response_model=BoatOut, status_code=status.HTTP_201_CREATED)
def create_boat(payload: BoatIn, session: SessionDep) -> BoatProfile:
    """Create a boat; its inventory starts from the default sails.

    A boat of a type a crew added starts with its copy of that type's default table (SCRUM-951),
    so it can be planned with at once. Only the J/120 has a seed: every other table is uploaded.
    """
    boat = BoatProfile.create(
        payload.name,
        boat_type=payload.type,
        loa_m=payload.loa_m,
        beam_m=payload.beam_m,
        draft_m=payload.draft_m,
    )
    session.add(boat)
    # Flushed here, not left to the transaction's commit: the response is serialised before the
    # dependency closes, and an unflushed row has no id to serialise.
    session.flush()
    return boat


@router.get("/boats", response_model=list[BoatOut])
def list_boats(session: SessionDep) -> list[BoatProfile]:
    """Every boat, oldest first."""
    return list(session.scalars(select(BoatProfile).order_by(BoatProfile.id)))


@router.get("/boats/{boat_id}", response_model=BoatOut)
def read_boat(boat_id: int, session: SessionDep) -> BoatProfile:
    """One boat and its inventory."""
    return boat_or_404(session, boat_id)


@router.patch("/boats/{boat_id}", response_model=BoatOut)
def update_boat(boat_id: int, payload: BoatPatch, session: SessionDep) -> BoatProfile:
    """Change a boat's details; every edit bumps its version, so later runs see a new one."""
    boat = boat_or_404(session, boat_id)
    for field, value in payload.model_dump(exclude_unset=True).items():
        if value is not None:
            setattr(boat, field, value)
    boat.version += 1
    session.flush()
    return boat


@router.delete("/boats/{boat_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_boat(boat_id: int, session: SessionDep) -> Response:
    """Remove a boat, its inventory and its polar sets. Saved runs keep their pins."""
    session.delete(boat_or_404(session, boat_id))
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/boats/{boat_id}/sails", response_model=SailOut, status_code=status.HTTP_201_CREATED)
def add_sail(boat_id: int, payload: SailIn, session: SessionDep) -> Sail:
    """Add a sail to the inventory, after the ones already there."""
    boat = boat_or_404(session, boat_id)
    sail = Sail(name=payload.name, position=len(boat.sails))
    boat.sails.append(sail)
    boat.version += 1
    session.flush()
    return sail


@router.patch("/boats/{boat_id}/sails/{sail_id}", response_model=SailOut)
def rename_sail(boat_id: int, sail_id: int, payload: SailIn, session: SessionDep) -> Sail:
    """Rename a sail; its position is unchanged."""
    boat = boat_or_404(session, boat_id)
    sail = sail_on_boat(boat, sail_id)
    sail.name = payload.name
    boat.version += 1
    return sail


@router.delete("/boats/{boat_id}/sails/{sail_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_sail(boat_id: int, sail_id: int, session: SessionDep) -> Response:
    """Remove a sail from the inventory."""
    boat = boat_or_404(session, boat_id)
    boat.sails.remove(sail_on_boat(boat, sail_id))
    boat.version += 1
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.put("/boats/{boat_id}/sails/order", response_model=list[SailOut])
def reorder_sails(boat_id: int, payload: SailOrder, session: SessionDep) -> list[Sail]:
    """Set the inventory order; the payload must name every sail of the boat exactly once."""
    boat = boat_or_404(session, boat_id)
    by_id = {sail.id: sail for sail in boat.sails}
    if set(payload.ids) != set(by_id) or len(payload.ids) != len(by_id):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            f"ids must name every sail of boat {boat.id} exactly once",
        )
    for position, sail_id in enumerate(payload.ids):
        by_id[sail_id].position = position
    boat.version += 1
    return [by_id[sail_id] for sail_id in payload.ids]
