"""The chart tiles the planner fetches for the browser (SCRUM-712).

The course is drawn over a nautical chart, and MapLibre asks for that chart as slippy tiles in Web
Mercator. Most services answer that box directly, but the CHS ENC service answers only a
latitude-longitude GetMap: asked for `EPSG:3857` it returns a blank tile. A browser cannot fix the
axis order, and a raster source substitutes only `{bbox-epsg-3857}`, so the planner asks CHS itself
and hands MapLibre a PNG at `/v1/chart/tiles/...`.

This module is the table and the arithmetic: one row per chart the route may fetch, and the tile's
bounding box in the order the service wants. `app/chart_api.py` is the route, the bound and the
fetch. A row names a fixed host, so the route cannot be pointed at another one: the browser sends a
source id, never a URL.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from urllib.parse import urlencode

# A slippy tile is 256 px, and MapLibre renders 20 zoom levels; a tile past the last one is a
# refusal rather than a request no service can answer.
TILE_SIZE = 256
MAX_ZOOM = 19


@dataclass(frozen=True)
class ChartSource:
    """A WMS the route may fetch, with the request it wants for one tile."""

    id: str
    # The service's short name, as the refusal sentences read it.
    label: str
    url: str
    layers: str
    version: str
    crs: str


# CHS is the Canadian counterpart of the NOAA paper chart, and the one row MapLibre cannot request
# itself. The layers are every layer the service publishes, as wind-map asks for them (SCRUM-342);
# `CRS:84` is the latitude-longitude box in longitude, latitude order, which is what the service
# answers without a blank tile.
CHART_SOURCES: dict[str, ChartSource] = {
    "chs_chart": ChartSource(
        id="chs_chart",
        label="CHS",
        url=(
            "https://egisp.dfo-mpo.gc.ca/arcgis/rest/services/chs/"
            "ENC_MaritimeChartService/MapServer/exts/MaritimeChartService/WMSServer"
        ),
        layers="0,1,2,3,4,5,6,7,8,9,10,11,12",
        version="1.3.0",
        crs="CRS:84",
    ),
}


class ChartError(ValueError):
    """A tile the planner will not fetch, with the sentence the caller is shown."""


def source(name: str) -> ChartSource:
    """The row for this source id, or a refusal that names what the route does serve."""
    found = CHART_SOURCES.get(name)
    if found is None:
        known = ", ".join(sorted(CHART_SOURCES))
        raise ChartError(f"no chart source named {name!r}; this route serves {known}")
    return found


def tile_bounds(z: int, x: int, y: int) -> tuple[float, float, float, float]:
    """`(west, south, east, north)` in degrees for one slippy tile.

    The standard Web Mercator tile grid, inverted: the longitude is linear in `x`, and the latitude
    comes back through the inverse Mercator projection, which is why a tile near 48 N is shorter in
    latitude than it is wide in longitude. Refused by name outside the grid, so a caller cannot ask
    a service for a box that does not exist.
    """
    if not 0 <= z <= MAX_ZOOM:
        raise ChartError(f"zoom {z} is outside 0-{MAX_ZOOM}")
    span = 2**z
    if not (0 <= x < span and 0 <= y < span):
        raise ChartError(f"tile {x}/{y} is outside zoom {z}, which is {span} tiles a side")
    west = x / span * 360.0 - 180.0
    east = (x + 1) / span * 360.0 - 180.0
    north = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * y / span))))
    south = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * (y + 1) / span))))
    return (west, south, east, north)


def get_map_url(item: ChartSource, z: int, x: int, y: int) -> str:
    """The `GetMap` request for one tile, in the axis order the row's service wants."""
    west, south, east, north = tile_bounds(z, x, y)
    query = urlencode(
        {
            "service": "WMS",
            "version": item.version,
            "request": "GetMap",
            "layers": item.layers,
            "styles": "",
            # 1.3.0 names its coordinate system in `CRS`, and `CRS:84` means longitude, latitude.
            "crs": item.crs,
            "bbox": f"{west:.6f},{south:.6f},{east:.6f},{north:.6f}",
            "width": TILE_SIZE,
            "height": TILE_SIZE,
            "format": "image/png",
            "transparent": "true",
        }
    )
    return f"{item.url}?{query}"
