"""Events and the place library (SCRUM-993)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import geocode
from app.coordinates import CoordinateRefusal, Position, parse_position
from app.dependencies import SessionDep
from app.models import (
    Event,
    Leg,
    Place,
)
from app.places import needs_review, normalise_aliases, precision_m, short_code, unique_code
from app.schemas import (
    EventIn,
    EventOut,
    PlaceIn,
    PlaceLookupOut,
    PlaceOut,
    PlacePatch,
)

router = APIRouter()


@router.post("/events", response_model=EventOut, status_code=status.HTTP_201_CREATED)
def create_event(payload: EventIn, session: SessionDep) -> Event:
    """Create a race weekend with its legs."""
    event = Event(
        name=payload.name,
        starts_on=payload.starts_on,
        time_zone=payload.time_zone,
        legs=[
            Leg(number=leg.number, name=leg.name, starts_at=leg.starts_at) for leg in payload.legs
        ],
    )
    session.add(event)
    session.flush()
    return event


@router.get("/events", response_model=list[EventOut])
def list_events(session: SessionDep) -> list[Event]:
    """Every event, oldest first."""
    return list(session.scalars(select(Event).order_by(Event.id)))


def _place_out(place: Place) -> PlaceOut:
    """A stored place with both notations and the precision its capture implies."""
    point = Position(latitude=place.latitude, longitude=place.longitude)
    return PlaceOut(
        id=place.id,
        venue=place.venue,
        name=place.name,
        code=place.code,
        latitude=place.latitude,
        longitude=place.longitude,
        kind=place.kind,
        status=place.status,
        method=place.method,
        zoom=place.zoom,
        precision_m=place.precision_m,
        needs_review=needs_review(place.zoom),
        captured_by=place.captured_by,
        captured_at=place.captured_at,
        aliases=list(place.aliases),
        coordinate_decimal=point.decimal(),
        coordinate_minutes=point.degrees_minutes(),
    )


def _claim_names(
    session: Session,
    venue: str,
    name: str,
    aliases: list[str],
    *,
    excluding: int | None = None,
) -> None:
    """Refuse a name or alias another place at the venue already answers to.

    Two places with the same handle is how a crew places the wrong buoy: the library offers a
    match and cannot say which one the document meant.
    """
    claimed: dict[str, str] = {}
    for other in session.scalars(select(Place).where(Place.venue == venue)):
        if other.id == excluding:
            continue
        for label in [other.name, *other.aliases]:
            claimed[label.casefold()] = other.name
    for label in [name, *aliases]:
        clash = claimed.get(label.casefold())
        if clash is not None:
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                f"'{label}' already names place '{clash}' at {venue}; one name is one mark",
            )


@router.post("/places", response_model=PlaceOut, status_code=status.HTTP_201_CREATED)
def create_place(payload: PlaceIn, session: SessionDep) -> PlaceOut:
    """Save a chart position the crew captured, as the chart prints it."""
    venue = " ".join(payload.venue.split())
    name = " ".join(payload.name.split())
    try:
        point = parse_position(payload.position)
    except CoordinateRefusal as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, f"position: {error}") from error
    aliases = normalise_aliases(payload.aliases, name)
    _claim_names(session, venue, name, aliases)
    taken = [row.code for row in session.scalars(select(Place).where(Place.venue == venue))]
    if payload.code is not None and payload.code.upper() in {code.upper() for code in taken}:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"code '{payload.code.upper()}' is already used at {venue}",
        )
    place = Place(
        venue=venue,
        name=name,
        code=unique_code(payload.code or short_code(name), taken),
        latitude=point.latitude,
        longitude=point.longitude,
        kind=payload.kind,
        method=payload.method,
        zoom=payload.zoom,
        precision_m=precision_m(point.latitude, payload.zoom),
        captured_by=payload.captured_by.strip() or "crew",
        aliases=aliases,
    )
    session.add(place)
    session.flush()
    return _place_out(place)


@router.get("/places", response_model=list[PlaceOut])
def search_places(
    session: SessionDep,
    venue: str | None = None,
    q: str | None = None,
) -> list[PlaceOut]:
    """The place library, by venue, filtered on name, code or alias.

    A venue narrows the list; without one the search is global, which is what the next race's
    document needs when it names a mark a previous race already placed.
    """
    query = select(Place).order_by(Place.name)
    if venue is not None:
        query = query.where(Place.venue == " ".join(venue.split()))
    rows = list(session.scalars(query))
    needle = " ".join((q or "").split()).casefold()
    if needle:
        rows = [
            row
            for row in rows
            if needle in row.name.casefold()
            or needle in row.code.casefold()
            or any(needle in alias.casefold() for alias in row.aliases)
        ]
    return [_place_out(row) for row in rows]


@router.get(
    "/place-lookup",
    response_model=list[PlaceLookupOut],
    responses={
        502: {"description": "The lookup service failed or answered something that is not a place"}
    },
)
def lookup_places(
    q: Annotated[str, Query(min_length=2, max_length=80)],
) -> list[PlaceLookupOut]:
    """A place name looked up on OpenStreetMap's Nominatim (SCRUM-954).

    The bar's field asks this, not the saved places: the owner's point was that the app has no
    notion of a saved place. Nothing is stored, and a failure is a named 502, so the field can say
    the lookup failed instead of a list that reads as no such place.
    """
    try:
        found = geocode.lookup(q)
    except geocode.LookupFailed as error:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, str(error)) from error
    return [
        PlaceLookupOut(
            name=place.name,
            region=place.region,
            country=place.country,
            latitude=place.latitude,
            longitude=place.longitude,
        )
        for place in found
    ]


@router.patch("/places/{place_id}", response_model=PlaceOut)
def correct_place(place_id: int, payload: PlacePatch, session: SessionDep) -> PlaceOut:
    """Correct a saved place: the library changes, and every race that uses it inherits the fix.

    A correction is a new capture, so the place drops back to `captured`; nothing here can claim
    the documents supplied the position. The short code stays as it was, because it is the name a
    chartplotter file already carries.
    """
    place = session.get(Place, place_id)
    if place is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"place {place_id} not found")
    name = " ".join(payload.name.split()) if payload.name is not None else place.name
    aliases = normalise_aliases(
        payload.aliases if payload.aliases is not None else place.aliases, name
    )
    _claim_names(session, place.venue, name, aliases, excluding=place.id)
    place.name = name
    place.aliases = aliases
    if payload.position is not None:
        try:
            point = parse_position(payload.position)
        except CoordinateRefusal as error:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT, f"position: {error}"
            ) from error
        place.latitude = point.latitude
        place.longitude = point.longitude
        place.method = "coordinate"
        place.status = "captured"
        place.precision_m = precision_m(point.latitude, payload.zoom or place.zoom)
    if payload.zoom is not None:
        place.zoom = payload.zoom
        place.precision_m = precision_m(place.latitude, payload.zoom)
    if payload.kind is not None:
        place.kind = payload.kind
    if payload.captured_by is not None:
        place.captured_by = payload.captured_by.strip() or place.captured_by
    session.flush()
    return _place_out(place)
