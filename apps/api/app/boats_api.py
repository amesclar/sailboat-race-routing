"""Boat types, boats and their sails (SCRUM-993)."""

from __future__ import annotations

from collections.abc import Sequence

from fastapi import APIRouter, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.boat_tuning import (
    ADJUSTMENT_FACTOR_DEFAULT,
    CHANGE_MARGIN_DEFAULT,
    SAIL_CHANGE_PENALTY_SECONDS_DEFAULT,
    TACK_GYBE_PENALTY_SECONDS_DEFAULT,
)
from app.boat_types import (
    stored_type,
    table_of,
    table_rows,
)
from app.dependencies import SessionDep, boat_or_404, sail_on_boat
from app.models import (
    BoatProfile,
    BoatType,
    PolarSet,
    Sail,
)
from app.polar_sets import assign_table, parsed_cells, write_table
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


def _set_inventory(session: Session, boat: BoatProfile, names: Sequence[str]) -> None:
    """Replace a boat's inventory with the names given, in that order (SCRUM-1011).

    A blank name is dropped rather than stored, so a trailing comma in the form's list costs
    nothing. The delete is flushed before the inserts: a sail's name is unique on its boat, so a
    row that keeps its name would collide with the one still waiting to go.
    """
    cleaned = [name.strip() for name in names if name.strip()]
    boat.sails.clear()
    session.flush()
    boat.sails.extend(Sail(name=name, position=index) for index, name in enumerate(cleaned))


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
    # Checked before anything is written, so a refused table leaves no half-made type behind.
    cells = None if payload.data is None else parsed_cells(payload)
    if payload.polar_set_id is not None:
        source = payload.source.strip() or "polar assigned through the JSON API"
    else:
        source = payload.source.strip() or f"{payload.format.upper()} upload through the JSON API"
    boat_type = BoatType(
        name=name,
        loa_m=payload.loa_m,
        beam_m=payload.beam_m,
        draft_m=payload.draft_m,
        source=source,
    )
    session.add(boat_type)
    session.flush()
    # A type may be stored with no table yet (SCRUM-1206): a boat linked to it keeps its no-polar
    # message and cannot be planned until a table is loaded. It may also start from an existing
    # polar table (SCRUM-1363).
    if payload.polar_set_id is not None:
        assign_table(session, boat_type, payload.polar_set_id)
    elif cells is not None:
        boat_type.polar_sets.append(table_rows(cells, f"{name} polar", boat_type.source, "generic"))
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
    cells = None if payload.data is None else parsed_cells(payload)
    if payload.polar_set_id is not None:
        # Checked before the fields are touched, for the same reason (SCRUM-1363).
        polar = session.get(PolarSet, payload.polar_set_id)
        if polar is None:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT,
                f"polar set {payload.polar_set_id} not found",
            )
    boat_type.name = name
    boat_type.loa_m = payload.loa_m
    boat_type.beam_m = payload.beam_m
    boat_type.draft_m = payload.draft_m
    if payload.polar_set_id is not None:
        boat_type.source = payload.source.strip() or "polar assigned through the JSON API"
        assign_table(session, boat_type, payload.polar_set_id)
    else:
        boat_type.source = (
            payload.source.strip() or f"{payload.format.upper()} upload through the JSON API"
        )
    if cells is not None:
        table = table_of(boat_type)
        write_table(
            session,
            boat_type,
            f"{name} polar",
            boat_type.source,
            table.confidence if table is not None else "generic",
            cells,
        )
    # A rename shows on every boat linked to the type at once (SCRUM-1206): the list label each
    # boat row carries follows the link.
    linked = select(BoatProfile).where(BoatProfile.boat_type_id == boat_type.id)
    for boat in session.scalars(linked):
        boat.type = name
    return boat_type


@router.post("/boats", response_model=BoatOut, status_code=status.HTTP_201_CREATED)
def create_boat(payload: BoatIn, session: SessionDep) -> BoatProfile:
    """Create a boat; its inventory starts from the default sails.

    A boat of a type a crew added starts with its copy of that type's default table (SCRUM-951),
    so it can be planned with at once. Only the J/120 has a seed: every other table is uploaded.
    """
    boat_type = session.get(BoatType, payload.boat_type_id)
    if boat_type is None:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, f"boat type {payload.boat_type_id} not found"
        )
    boat = BoatProfile.create(
        payload.name,
        boat_type_id=boat_type.id,
        type_name=boat_type.name,
        adjustment_factor=(
            ADJUSTMENT_FACTOR_DEFAULT
            if payload.adjustment_factor is None
            else payload.adjustment_factor
        ),
        change_margin=(
            CHANGE_MARGIN_DEFAULT if payload.change_margin is None else payload.change_margin
        ),
        sail_change_penalty_seconds=(
            SAIL_CHANGE_PENALTY_SECONDS_DEFAULT
            if payload.sail_change_penalty_seconds is None
            else payload.sail_change_penalty_seconds
        ),
        tack_gybe_penalty_seconds=(
            TACK_GYBE_PENALTY_SECONDS_DEFAULT
            if payload.tack_gybe_penalty_seconds is None
            else payload.tack_gybe_penalty_seconds
        ),
    )
    if payload.sails is not None:
        _set_inventory(session, boat, payload.sails)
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
    changes = payload.model_dump(exclude_unset=True)
    # The inventory is rows, not a column, so it is written by its own helper (SCRUM-1011).
    sails = changes.pop("sails", None)
    type_id = changes.pop("boat_type_id", None)
    if type_id is not None:
        boat_type = session.get(BoatType, type_id)
        if boat_type is None:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT, f"boat type {type_id} not found"
            )
        boat.boat_type_id = boat_type.id
        boat.type = boat_type.name
    for field, value in changes.items():
        if value is not None:
            setattr(boat, field, value)
    if sails is not None:
        _set_inventory(session, boat, sails)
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
