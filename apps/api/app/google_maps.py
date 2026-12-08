"""The Google satellite base's session (SCRUM-822).

Google's Map Tiles API does not serve a bare tile template. A key opens a session, the session's
token names the template the browser may request, and the session expires; so the browser asks this
service for one and the key never leaves the process.

Two rules follow from Google's own terms and are the reason this is a session rather than a proxy:
the imagery may be displayed and not stored, so nothing here caches a tile; and the session is a
credential, so it is held for this process only, renewed a minute before it lapses, and never
written to a log or a file.
"""

from __future__ import annotations

import time
from dataclasses import dataclass

import httpx

CREATE_SESSION_URL = "https://tile.googleapis.com/v1/createSession"
TILE_URL_PREFIX = "https://tile.googleapis.com/v1/2dtiles"
ATTRIBUTION = "© Google"
TIMEOUT_SECONDS = 10.0

# Google's session lasts up to a day. Renewing a minute early means a tile is never requested with a
# token that expired between the answer and the first draw.
RENEW_BEFORE_SECONDS = 60
# What a session is taken to last when Google's answer carries no usable expiry.
DEFAULT_LIFETIME_SECONDS = 3_600


class GoogleMapsError(RuntimeError):
    """Google could not be asked, or answered something that is not a session."""


@dataclass(frozen=True)
class GoogleSession:
    """One session: its token, the template it names and when it lapses."""

    session: str
    tile_url: str
    expires_at: int


def fetch(key: str) -> httpx.Response:
    """Ask Google for a session. A function, so a test answers instead of Google."""
    return httpx.post(
        CREATE_SESSION_URL,
        params={"key": key},
        json={"mapType": "satellite", "language": "en-US", "region": "US"},
        timeout=TIMEOUT_SECONDS,
    )


def tile_template(session: str) -> str:
    """The XYZ template a MapLibre raster source fills in, with the session attached."""
    return f"{TILE_URL_PREFIX}/{{z}}/{{x}}/{{y}}?session={session}"


_held: GoogleSession | None = None


def reset() -> None:
    """Forget the held session. A test's, and nothing a route calls."""
    global _held
    _held = None


def session(key: str) -> GoogleSession:
    """The session in force, opening one when there is none or it is about to lapse.

    A page reload is not a reason to buy a second session: Google bills the create call, and a
    session that has a minute left still draws every tile the map asks for.
    """
    global _held
    now = int(time.time())
    if _held is not None and _held.expires_at - RENEW_BEFORE_SECONDS > now:
        return _held

    answer = fetch(key)
    if answer.status_code >= 400:
        raise GoogleMapsError(
            f"Google answered {answer.status_code} when asked for a Map Tiles session"
        )
    body: dict[str, object] = answer.json()
    token = body.get("session")
    if not isinstance(token, str) or not token:
        raise GoogleMapsError("Google answered a session without a token")
    expiry = body.get("expiry")
    expires_at = now + DEFAULT_LIFETIME_SECONDS
    if isinstance(expiry, int):
        expires_at = expiry
    _held = GoogleSession(session=token, tile_url=tile_template(token), expires_at=expires_at)
    return _held
