"""The earth as this planner uses it: one radius, one great-circle distance.

The distances here are a few nautical miles, so a sphere is plenty. The radius and the haversine
live here once: the evaluator, the SI/NOR intake, the route check and the weather lookup all ask
the same question of the same number (SCRUM-991).
"""

from __future__ import annotations

import math

# Mean earth radius in nautical miles.
EARTH_RADIUS_NM = 3440.065

LatLon = tuple[float, float]


def distance_nm(start: LatLon, end: LatLon) -> float:
    """The great-circle distance between two points, in nautical miles."""
    lat1, lon1 = math.radians(start[0]), math.radians(start[1])
    lat2, lon2 = math.radians(end[0]), math.radians(end[1])
    haversine = (
        math.sin((lat2 - lat1) / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    )
    return 2 * EARTH_RADIUS_NM * math.asin(min(1.0, math.sqrt(haversine)))
