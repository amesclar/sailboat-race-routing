#!/usr/bin/env python3
"""Probe Open-Meteo's grid cost and response size for SCRUM-1189 (weather grid cost spike).

Python 3 standard library only: no dependency is added, and nothing here is product code.

The probe has two parts:

* Offline geometry: point counts for a weather grid over the visible map (use case 1) and over
  a course box plus a margin (use case 2). No network is needed.
* Live checks against the free Open-Meteo API: what the `X-RateLimit-Cost` header charges for
  one request with many coordinates, how payload size and time grow with the number of
  locations and forecast days, and how one call compares with one call per point.

The default run spends about 450 weighted calls of the free allowance (10 000 a day, 600 a
minute). `--large` adds a single 400-location request (up to 550 more) and is meant to be run
on its own, a minute after any other run, because 600 is the per-minute cap.

Usage:
    python3 notes/probe-weather-grid-cost.py             # geometry + live checks (~460 calls)
    python3 notes/probe-weather-grid-cost.py --no-network  # geometry only
    python3 notes/probe-weather-grid-cost.py --large       # also try 400 locations in one URL
"""

from __future__ import annotations

import argparse
import json
import math
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

FORECAST = "https://api.open-meteo.com/v1/forecast"
MARINE = "https://marine-api.open-meteo.com/v1/marine"
HRRR = "ncep_hrrr_conus"
GFS = "ncep_gfs_seamless"
WIND_VARS = "wind_speed_10m,wind_direction_10m,wind_gusts_10m,temperature_2m"
WAVE_VARS = "wave_height,wave_period,wave_direction"
REF_LAT = 48.53
REF_LON = -122.95
SPACING_DEG = 0.03

# ---------------------------------------------------------------------------
# Offline geometry
# ---------------------------------------------------------------------------


def viewport_grid(width_px: int, height_px: int, spacing_px: int, max_dim: int = 20) -> tuple[int, int]:
    """Columns and rows for a view: one sample per `spacing_px`, capped per axis.

    The cap of 20 per axis is wind-map's (MAX_GRID_DIM, 20 x 20 = 400 points): Open-Meteo charges
    one weighted call per location against 600 a minute, so a larger view could never fit.
    """
    cols = min(max(2, round(width_px / spacing_px)), max_dim)
    rows = min(max(2, round(height_px / spacing_px)), max_dim)
    return cols, rows


def bbox_at_zoom(zoom: float, width_px: int, height_px: int, lat: float = REF_LAT) -> tuple[float, float]:
    """Approximate longitude and latitude span (degrees) of the visible map at a zoom."""
    lon_span = 360.0 * width_px / (256.0 * (2.0**zoom))
    lat_span = 360.0 * height_px / (256.0 * (2.0**zoom)) * math.cos(math.radians(lat))
    return lon_span, lat_span


def nm_per_degree(lat: float = REF_LAT) -> tuple[float, float]:
    """Nautical miles in one degree of latitude and of longitude at `lat`."""
    return 60.0, 60.0 * math.cos(math.radians(lat))


def course_box_grid(
    box_nm: tuple[float, float], spacing_nm: float, margin_nm: float
) -> tuple[int, int, float, float]:
    """Grid over a course box plus a margin, spacing one grid cell.

    Returns (cols, rows, width_deg, height_deg). The margin is applied on every side.
    """
    width_nm = box_nm[0] + 2.0 * margin_nm
    height_nm = box_nm[1] + 2.0 * margin_nm
    cols = int(math.floor(width_nm / spacing_nm + 1e-9)) + 1
    rows = int(math.floor(height_nm / spacing_nm + 1e-9)) + 1
    lat_nm, lon_nm = nm_per_degree()
    return cols, rows, width_nm / lon_nm, height_nm / lat_nm


def print_geometry() -> None:
    print(f"Ran at {datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')} (UTC)")
    print()
    print("## Use case 1 - grid over the visible map (viewport 1440 x 820 px)")
    width, height = 1440, 820
    print("| Spacing px | Cols x rows (cap 20) | Points |")
    print("| --- | --- | --- |")
    for spacing in (160, 120, 80, 60, 40):
        cols, rows = viewport_grid(width, height, spacing)
        note = " (preview)" if spacing == 160 else ""
        print(f"| {spacing}{note} | {cols} x {rows} | {cols * rows} |")
    print()
    print("Visible span and grid spacing in nautical miles at the working zooms (80 px grid):")
    print("| Zoom | Visible lon x lat (NM) | Grid spacing lon x lat (NM) | Points |")
    print("| --- | --- | --- | --- |")
    for zoom in (10, 11, 12):
        lon_span, lat_span = bbox_at_zoom(zoom, width, height)
        lat_nm, lon_nm = nm_per_degree()
        cols, rows = viewport_grid(width, height, 80)
        grid_lon_nm = lon_span * lon_nm / (cols - 1)
        grid_lat_nm = lat_span * lat_nm / (rows - 1)
        print(
            f"| {zoom} | {lon_span * lon_nm:.1f} x {lat_span * lat_nm:.1f} "
            f"| {grid_lon_nm:.2f} x {grid_lat_nm:.2f} | {cols * rows} |"
        )
    print()
    print("Wind-map's cells for comparison: HRRR 3 km = 1.62 NM; GFS 13 km = 7.0 NM; waves 25 km = 13.5 NM.")
    print()
    print("New points for a pan that reveals a strip of the view (80 px grid, 18 x 10):")
    for fraction in (0.1, 0.25, 0.5, 1.0):
        cols, rows = viewport_grid(width, height, 80)
        new_cols = math.ceil(cols * fraction)
        print(f"- pan revealing {int(fraction * 100)}% of the width: {new_cols} x {rows} = {new_cols * rows} new points")
    print()

    print("## Use case 2 - grid over a 20 x 12 NM course box plus a margin")
    print("Margin = one grid cell beyond the course box on every side (owner decision, 2026-12-16):")
    print("| Spacing NM | Margin NM | Cols x rows | Points |")
    print("| --- | --- | --- | --- |")
    for spacing in (1.0, 2.0, 3.0):
        cols, rows, _, _ = course_box_grid((20.0, 12.0), spacing, spacing)
        print(f"| {spacing:g} | {spacing:g} | {cols} x {rows} | {cols * rows} |")
    print()
    print("Other margins at 2 NM spacing, for comparison only:")
    print("| Margin NM | Meaning | Cols x rows | Points |")
    print("| --- | --- | --- | --- |")
    for margin, meaning in ((0.0, "no margin"), (2.0, "2 NM"), (3.0, "~30 min at 6 kn"), (4.0, "~40 min at 6 kn"), (5.0, "~45 min at 6-7 kn")):
        cols, rows, _, _ = course_box_grid((20.0, 12.0), 2.0, margin)
        print(f"| {margin:g} | {meaning} | {cols} x {rows} | {cols * rows} |")
    print()
    print("New points when one waypoint moves 2 NM and the box grows with it:")
    print("| Spacing NM | New points |")
    print("| --- | --- |")
    box = (20.0, 12.0)
    for spacing in (1.0, 2.0, 3.0):
        before_cols, before_rows, _, _ = course_box_grid(box, spacing, spacing)
        after_cols, _, _, _ = course_box_grid((22.0, 12.0), spacing, spacing)
        print(f"| {spacing:g} | {(after_cols - before_cols) * before_rows} |")
    print()
    cols, rows, width_deg, height_deg = course_box_grid(box, 2.0, 2.0)
    lat_nm, lon_nm = nm_per_degree()
    box_lon_deg = (20.0 + 4.0) / lon_nm
    box_lat_deg = (12.0 + 4.0) / lat_nm
    print(
        f"Example 2 NM grid over the 20 x 12 NM box with a 2 NM margin: {cols} x {rows} = {cols * rows} points, "
        f"box {box_lon_deg:.2f} deg lon x {box_lat_deg:.2f} deg lat around {REF_LAT}, {REF_LON}."
    )
    print()


# ---------------------------------------------------------------------------
# Live checks
# ---------------------------------------------------------------------------


def locations(n: int) -> tuple[str, str]:
    """n latitudes and longitudes on a small lattice around the San Juans."""
    side = math.ceil(math.sqrt(n))
    lats: list[str] = []
    lons: list[str] = []
    for index in range(n):
        row, col = divmod(index, side)
        lats.append(f"{REF_LAT + (row - side / 2) * SPACING_DEG:.4f}")
        lons.append(f"{REF_LON + (col - side / 2) * SPACING_DEG:.4f}")
    return ",".join(lats), ",".join(lons)


def get(url: str, params: dict[str, str]) -> tuple[int, dict[str, str], bytes, float, str]:
    query = urllib.parse.urlencode(params, safe=",")
    request_url = f"{url}?{query}"
    request = urllib.request.Request(request_url, headers={"User-Agent": "sailboat-race-routing-spike-SCRUM-1189"})
    started = time.monotonic()
    try:
        with urllib.request.urlopen(request, timeout=90) as response:
            body = response.read()
            return response.status, dict(response.headers.items()), body, time.monotonic() - started, request_url
    except urllib.error.HTTPError as error:
        body = error.read()
        return error.code, dict(error.headers.items()), body, time.monotonic() - started, request_url
    except Exception as error:  # noqa: BLE001 - a probe records the failure and goes on
        return 0, {}, str(error).encode(), time.monotonic() - started, request_url


def header(headers: dict[str, str], name: str) -> str:
    for key, value in headers.items():
        if key.lower() == name.lower():
            return value
    return "-"


def items_count(body: bytes) -> int:
    try:
        parsed = json.loads(body)
    except ValueError:
        return -1
    if isinstance(parsed, list):
        return len(parsed)
    if isinstance(parsed, dict) and parsed.get("error"):
        return -1
    return 1


def probe(
    label: str,
    url: str,
    params: dict[str, str],
) -> dict[str, object]:
    status, headers, body, elapsed, request_url = get(url, params)
    cost = header(headers, "x-ratelimit-cost")
    remaining = header(headers, "x-ratelimit-remaining")
    n = len(params.get("latitude", "").split(",")) if params.get("latitude") else 0
    row = {
        "label": label,
        "locations": n,
        "requests": 1,
        "http": status,
        "cost": cost,
        "remaining": remaining,
        "bytes": len(body),
        "seconds": round(elapsed, 2),
        "url_chars": len(request_url),
        "items": items_count(body),
    }
    print(
        f"| {label} | {row['locations']} | {row['requests']} | {row['http']} | {row['cost']} | "
        f"{row['bytes']} | {row['seconds']} | {row['url_chars']} | {row['items']} |"
    )
    time.sleep(0.35)
    return row


def print_header() -> None:
    print("| Check | Locations | Requests | HTTP | Cost | Bytes | Seconds | URL chars | Items |")
    print("| --- | --- | --- | --- | --- | --- | --- | --- | --- |")


def forecast_params(n: int, model: str = HRRR, days: int = 2, variables: str = WIND_VARS) -> dict[str, str]:
    lat, lon = locations(n)
    return {
        "latitude": lat,
        "longitude": lon,
        "hourly": variables,
        "forecast_days": str(days),
        "models": model,
        "wind_speed_unit": "kn",
        "timezone": "GMT",
    }


def marine_params(n: int, days: int = 1) -> dict[str, str]:
    lat, lon = locations(n)
    return {
        "latitude": lat,
        "longitude": lon,
        "hourly": WAVE_VARS,
        "forecast_days": str(days),
        "models": "ncep_gfswave025",
        "timezone": "GMT",
    }


def print_live_checks(large: bool) -> None:
    print("## Live Open-Meteo checks")
    print()
    print("### What the cost header charges")
    print_header()
    probe("HRRR 2 days, 4 vars, 1 location", FORECAST, forecast_params(1))
    probe("HRRR 2 days, 4 vars, 2 locations", FORECAST, forecast_params(2))
    probe("HRRR 1 day, 4 vars, 2 locations", FORECAST, {**forecast_params(2, days=1)})
    probe("GFS 1 day, 1 var, 2 locations", FORECAST, forecast_params(2, model=GFS, days=1, variables="wind_speed_10m"))
    probe("GFS 16 days, 2 vars, 1 location", FORECAST, forecast_params(1, model=GFS, days=16, variables="wind_speed_10m,wind_direction_10m"))
    probe("GFS 16 days, 2 vars, 10 locations", FORECAST, forecast_params(10, model=GFS, days=16, variables="wind_speed_10m,wind_direction_10m"))
    probe("Marine 1 day, 3 vars, 1 location", MARINE, marine_params(1))
    probe("Marine 1 day, 3 vars, 2 locations", MARINE, marine_params(2))
    print()

    print("### One call with many coordinates: wind (HRRR, 2 days, 4 vars)")
    print_header()
    for n in (1, 10, 25, 50, 100, 200):
        probe(f"wind, {n} locations", FORECAST, forecast_params(n))
    print()

    print("### One call with many coordinates: waves (marine, 1 day, 3 vars)")
    print_header()
    for n in (1, 10, 25):
        probe(f"waves, {n} locations", MARINE, marine_params(n))
    print()

    print("### One call of 10 locations against 10 calls of 1 location (HRRR, 2 days, 4 vars)")
    print_header()
    probe("one call, 10 locations", FORECAST, forecast_params(10))
    started = time.monotonic()
    total_cost = 0.0
    single = 0
    for _ in range(10):
        status, headers, body, _, _ = get(FORECAST, forecast_params(1))
        if status == 200:
            single += items_count(body)
        try:
            total_cost += float(header(headers, "x-ratelimit-cost"))
        except ValueError:
            pass
        time.sleep(0.1)
    elapsed = time.monotonic() - started
    print(
        f"| 10 calls, 1 location each | 10 | 10 | - | {total_cost:g} | - | {elapsed:.2f} | - | {single} |"
    )
    print()

    print("### Recorded usage headers (last reply of this run)")
    status, headers, _, _, _ = get(FORECAST, forecast_params(1))
    for name in ("x-ratelimit-limit", "x-ratelimit-remaining", "x-ratelimit-window", "x-ratelimit-reset", "x-ratelimit-cost"):
        print(f"- {name}: {header(headers, name)}")
    print()



def print_large() -> None:
    """One 400-location request, alone: it spends 400 of the 600 calls a minute allows."""
    print("## A single request with 400 locations (wind, HRRR, 2 days, 4 vars)")
    print_header()
    row = probe("wind, 400 locations, one GET", FORECAST, forecast_params(400))
    if row["http"] != 200:
        probe("wind, 150 locations, one GET", FORECAST, forecast_params(150))
    print()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no-network", action="store_true", help="geometry only")
    parser.add_argument("--large", action="store_true", help="only the 400-location request, alone")
    args = parser.parse_args()
    print_geometry()
    if args.no_network:
        return
    if args.large:
        print_large()
    else:
        print_live_checks(False)


if __name__ == "__main__":
    main()
