"""The place library: one named chart position, reusable across the races at a venue.

A mark the Sailing Instructions name but never locate has to be found on a chart once. This module
holds the rules that make that capture trustworthy and reusable: the short code a GPX waypoint can
carry, the precision a click at a given zoom actually implies, and the alias list that lets the
next race's document resolve to the place the crew already captured.

Nothing here touches the database or the map. `app.api` stores what these functions produce.
"""

from __future__ import annotations

from collections.abc import Iterable
from math import cos, radians

# The kinds of thing a race document names. Deliberately a closed list: "other" is the escape, so
# a new kind is a decision made here rather than a spelling on someone's screen.
PLACE_KINDS: tuple[str, ...] = (
    "buoy",
    "can",
    "light",
    "headland",
    "bridge",
    "dock",
    "gate centre",
    "start-line end",
    "finish-line end",
    "other",
)

# A GPX waypoint name is ASCII and short, because the chartplotter is not chosen yet. The same
# limit the exporter uses for `WP01..WPn` is the one a place code has to live inside.
SHORT_CODE_MAX = 8
# Below this zoom a click is a wide gesture: the pixel under the cursor covers hundreds of metres.
LOW_ZOOM = 12.0
# Metres per pixel of a Web Mercator tile at the equator and zoom 0.
_EARTH_CIRCUMFERENCE_M = 40075016.686


def short_code(name: str) -> str:
    """A place name as a GPX-safe code: ASCII letters and digits, at most eight of them."""
    code = "".join(
        character for character in name.upper() if character.isascii() and character.isalnum()
    )[:SHORT_CODE_MAX]
    return code or "PLACE"


def unique_code(base: str, taken: Iterable[str]) -> str:
    """The code itself, or the first numbered variant of it the route does not already use."""
    used = {code.upper() for code in taken}
    if base.upper() not in used:
        return base.upper()
    for suffix in range(2, 100):
        tail = str(suffix)
        candidate = base[: SHORT_CODE_MAX - len(tail)] + tail
        if candidate.upper() not in used:
            return candidate.upper()
    raise ValueError(f"no free short code is left for '{base}'")


def metres_per_pixel(latitude: float, zoom: float) -> float:
    """How much ground one screen pixel covers at a latitude and zoom, in metres."""
    return _EARTH_CIRCUMFERENCE_M * abs(cos(radians(latitude))) / (256 * 2**zoom)


def precision_m(latitude: float, zoom: float | None) -> float | None:
    """The precision a capture implies: one pixel at that zoom, or nothing when zoom is unknown.

    This is the honesty label. A place captured at zoom 9 covers about a kilometre in one pixel,
    and the screen says so rather than presenting every pin as equally exact.
    """
    if zoom is None:
        return None
    return round(metres_per_pixel(latitude, zoom), 1)


def needs_review(zoom: float | None) -> bool:
    """True when the capture was made too far out for the pin to be more than a neighbourhood."""
    return zoom is not None and zoom < LOW_ZOOM


def normalise_aliases(aliases: Iterable[str], name: str) -> list[str]:
    """The alias list with blanks, repeats and the place's own name removed, in a stable order.

    Case is kept for display and ignored for matching, because the same buoy is "GREEN 3" in one
    race's SI and "Green 3" in the next.
    """
    seen = {name.strip().casefold()}
    cleaned: list[str] = []
    for alias in aliases:
        text = " ".join(alias.split())
        key = text.casefold()
        if not text or key in seen:
            continue
        seen.add(key)
        cleaned.append(text)
    return cleaned
