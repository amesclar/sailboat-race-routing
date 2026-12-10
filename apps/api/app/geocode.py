"""`GET /v1/place-lookup`: a place name asked of OpenStreetMap's Nominatim (SCRUM-954).

The top bar's field used to search the places a crew had captured, so a port nobody had placed could
not be found. This module asks Nominatim instead, because the ticket's bar is a source with no key
and no account.

Nominatim's usage policy is part of the contract, not advice: one request a second, a `User-Agent`
that names the application, and no heavy use. The throttle and the header below keep the first two
here rather than trusting each caller; a repeat is kept for ten minutes, because the same port is
typed more than once in a session and an answer does not move in a day.

A failure is `LookupFailed`, which the route turns into a named 502: the field says the lookup
failed rather than a list that reads as no such place.
"""

from __future__ import annotations

import time
from dataclasses import dataclass

import httpx

NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
# The policy asks for a way to reach the operator behind the traffic; the repository is that way.
USER_AGENT = "sailboat-race-routing (https://github.com/amesclar/sailboat-race-routing)"
TIMEOUT_SECONDS = 8.0
# Enough rows to tell two places of the same name apart, and no more: the list is a picker.
LIMIT = 6
# The policy's one request a second, held between the process's own asks.
MIN_SECONDS = 1.0
CACHE_SECONDS = 600.0


class LookupFailed(Exception):
    """The lookup service could not be asked, or answered something that is not a place list."""


@dataclass(frozen=True)
class LookupPlace:
    """One place the lookup found: its name, where it is, and the point the chart moves to."""

    name: str
    region: str
    country: str
    latitude: float
    longitude: float


@dataclass(frozen=True)
class _Held:
    """An answer and the moment it arrived, so the cache can expire it."""

    at: float
    places: list[LookupPlace]


_cache: dict[str, _Held] = {}
_last = float("-inf")


def fetch(url: str, params: dict[str, str | int]) -> httpx.Response:
    """Ask Nominatim. A function, so a test answers instead of the open internet."""
    return httpx.get(
        url,
        params=params,
        timeout=TIMEOUT_SECONDS,
        headers={"User-Agent": USER_AGENT, "Accept-Language": "en"},
    )


def _throttle() -> None:
    """Wait out the policy's second between two asks, and remember when the next one may go."""
    global _last
    pause = MIN_SECONDS - (time.monotonic() - _last)
    if pause > 0:
        time.sleep(pause)
    _last = time.monotonic()


def _place(entry: object) -> LookupPlace | None:
    """One row as a place, or `None` when it carries no point a chart could move to."""
    if not isinstance(entry, dict):
        return None
    try:
        latitude = float(entry["lat"])
        longitude = float(entry["lon"])
    except (KeyError, TypeError, ValueError):
        return None
    address = entry.get("address") or {}
    name = str(entry.get("name") or str(entry.get("display_name") or "").split(",")[0]).strip()
    if not name:
        return None
    region = str(address.get("state") or address.get("county") or address.get("region") or "")
    country = str(address.get("country") or "")
    return LookupPlace(
        name=name,
        region=region.strip(),
        country=country.strip(),
        latitude=latitude,
        longitude=longitude,
    )


def lookup(query: str) -> list[LookupPlace]:
    """The places Nominatim answers to these words, nearest the whole name first."""
    words = " ".join(query.split())
    key = words.casefold()
    held = _cache.get(key)
    if held is not None and time.monotonic() - held.at < CACHE_SECONDS:
        return list(held.places)

    _throttle()
    try:
        answer = fetch(
            NOMINATIM_URL,
            {
                "q": words,
                "format": "jsonv2",
                "addressdetails": 1,
                "limit": LIMIT,
            },
        )
    except httpx.HTTPError as error:
        raise LookupFailed(f"the place lookup could not be reached: {error}") from error
    if answer.status_code >= 400:
        raise LookupFailed(f"the place lookup answered {answer.status_code}")
    try:
        rows = answer.json()
    except ValueError as error:
        raise LookupFailed("the place lookup answered something that is not JSON") from error
    if not isinstance(rows, list):
        raise LookupFailed("the place lookup answered something that is not a list")

    places = [place for place in (_place(row) for row in rows) if place is not None]
    _cache[key] = _Held(at=time.monotonic(), places=places)
    return list(places)
