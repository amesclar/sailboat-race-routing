"""The headers every response carries (SCRUM-998).

One place, because the page, the JSON API and `/health` are one process: a single container gets one
copy of each header, and the composed stack's nginx sets its own copy and hides this one, so no
response carries two (apps/web/nginx.conf).

The content policy is written for the page this repository builds: its own script, the map's
workers from `blob:` URLs, inline styles MapLibre sets as it draws, and the chart, imagery and
sprite origins the chart rows name in `apps/web/src/chartSources.ts`. Nothing else is admitted.
"""

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

# The origins the chart loads from: NOAA's WMS, Esri's imagery, the Seamap style with its vector
# tiles and sprites, the OpenSeaMap seamarks, the CHS depth WMS, and the Google Maps tile session.
CHART_ORIGINS = (
    "https://gis.charttools.noaa.gov",
    "https://server.arcgisonline.com",
    "https://tile.googleapis.com",
    "https://tiles.openseamap.org",
    "https://tiles.openwaters.io",
    "https://tiles.versatiles.org",
    "https://nonna-geoserver.data.chs-shc.ca",
)

CONTENT_SECURITY_POLICY = "; ".join(
    (
        "default-src 'self'",
        "script-src 'self'",
        # MapLibre writes element styles as it draws; a policy without this blocks them.
        "style-src 'self' 'unsafe-inline'",
        "img-src 'self' data: blob: " + " ".join(CHART_ORIGINS),
        "connect-src 'self' data: blob: " + " ".join(CHART_ORIGINS),
        # MapLibre runs its workers from `blob:` URLs.
        "worker-src 'self' blob:",
        "child-src 'self' blob:",
        "font-src 'self'",
        "object-src 'none'",
        "base-uri 'self'",
        "form-action 'self'",
        "frame-ancestors 'none'",
    )
)

SECURITY_HEADERS = {
    "Content-Security-Policy": CONTENT_SECURITY_POLICY,
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "X-Frame-Options": "DENY",
}


class SecurityHeaders(BaseHTTPMiddleware):
    """Put the four headers on every response, whatever route answered it."""

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        response = await call_next(request)
        for name, value in SECURITY_HEADERS.items():
            response.headers.setdefault(name, value)
        return response
