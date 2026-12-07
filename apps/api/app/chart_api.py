"""`GET /v1/chart/tiles/{source}/{z}/{x}/{y}.png`: the chart the browser cannot fetch itself.

SCRUM-712. CHS answers only a latitude-longitude WMS request, and a MapLibre raster source can only
substitute a Web Mercator box, so this route takes the slippy tile the browser asked for, turns it
into the `GetMap` the service wants and returns its PNG.

Three rules keep it from being an open proxy. The route takes a source id and z/x/y, never a URL, so
it can only reach the hosts in `app/charts.py`. An upstream failure is a named 502/503, never a
blank tile the crew would read as open water. And each address gets its own minute
(`CHART_TILE_REQUESTS_PER_MINUTE`), because a map asks for dozens of tiles as it settles.

The tile itself is not cached here: the response carries `Cache-Control`, and the browser and the
CDN in front of the service keep the PNG, which is the layer that can hold a chart without growing
the service's own disk.
"""

from __future__ import annotations

import httpx
from fastapi import APIRouter, HTTPException, Request, Response, status

from app import charts
from app.limits import PlanRefused

router = APIRouter(prefix="/v1", tags=["charts"])

# A chart tile is a published raster: the same z/x/y answers the same PNG for as long as the
# service's edition runs, so a day is a conservative browser cache rather than a stale chart.
TILE_CACHE_CONTROL = "public, max-age=86400"
TIMEOUT_SECONDS = 10.0
USER_AGENT = "sailboat-race-routing"


def _client_address(request: Request) -> str:
    """The caller, as the proxy in front of the service reports it.

    nginx and Cloud Run both put the caller first in `X-Forwarded-For`; the socket address alone
    would count the proxy, and then one address's minute would be everyone's.
    """
    forwarded = request.headers.get("x-forwarded-for", "")
    first = forwarded.split(",")[0].strip()
    if first:
        return first
    return request.client.host if request.client else "unknown"


def fetch(url: str) -> httpx.Response:
    """Ask the upstream service for the tile. A function, so a test can answer instead of CHS."""
    return httpx.get(url, timeout=TIMEOUT_SECONDS, headers={"User-Agent": USER_AGENT})


@router.get(
    "/chart/tiles/{source}/{z}/{x}/{y}.png",
    response_class=Response,
    responses={
        404: {"description": "No such chart source, or a tile outside the grid"},
        429: {"description": "This address has asked for too many tiles this minute"},
        502: {"description": "The chart service failed or answered something that is not an image"},
    },
)
def read_chart_tile(request: Request, source: str, z: int, x: int, y: int) -> Response:
    """One chart tile as a PNG, fetched from the source the id names."""
    try:
        item = charts.source(source)
        url = charts.get_map_url(item, z, x, y)
    except charts.ChartError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from error

    limiter = request.app.state.tile_limiter
    try:
        limiter.admit(_client_address(request))
    except PlanRefused as refused:
        headers = (
            {"Retry-After": str(refused.retry_after)} if refused.retry_after is not None else {}
        )
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS, refused.message, headers=headers
        ) from refused

    try:
        answer = fetch(url)
    except httpx.HTTPError as error:
        raise HTTPException(
            status.HTTP_502_BAD_GATEWAY,
            f"the {item.label} chart service could not be reached: {error}",
        ) from error
    if answer.status_code >= 400:
        raise HTTPException(
            status.HTTP_502_BAD_GATEWAY,
            f"the {item.label} chart service answered {answer.status_code} for tile {z}/{x}/{y}",
        )
    kind = answer.headers.get("content-type", "").split(";")[0].strip()
    if not kind.startswith("image/"):
        raise HTTPException(
            status.HTTP_502_BAD_GATEWAY,
            f"the {item.label} chart service answered {kind or 'no content type'} rather than an "
            f"image for tile {z}/{x}/{y}",
        )
    return Response(
        answer.content,
        media_type=kind,
        headers={"Cache-Control": TILE_CACHE_CONTROL},
    )
