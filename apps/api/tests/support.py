"""Shared setup for the API tests (SCRUM-960): a polar the crew uploaded

No polar ships any more, so a test that needs a table posts it the way the crew does. The table is
the same generic J/120 grid the app used to seed, so a test that reads a speed still reads the
number it always read.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, date, datetime, timedelta
from typing import Any

from fastapi.testclient import TestClient

from app.polars import GENERIC_J120_SOURCE, generic_j120
from app.weather import Mode, Station
from app.weather_service import ConditionsService


def upload_generic_polar(client: TestClient, boat_id: int) -> dict[str, Any]:
    """Attach the generic J/120 table to a boat through the upload route, and answer its row."""
    response = client.post(
        f"/v1/boats/{boat_id}/polar-sets",
        json={
            "name": "J/120 generic",
            "source": GENERIC_J120_SOURCE,
            "confidence": "generic",
            "points": [
                {"twa_deg": twa, "tws_knots": tws, "speed_knots": speed}
                for twa, tws, speed in generic_j120()
            ],
        },
    )
    assert response.status_code == 201, response.text
    return dict(response.json())


def _hours(start: date, end: date) -> list[str]:
    """Every hour from the start date to the end date, inclusive, as the parsers read it."""
    moments: list[str] = []
    day = start
    while day <= end:
        moments.extend(f"{day.isoformat()}T{hour:02d}:00" for hour in range(24))
        day += timedelta(days=1)
    return moments


class ConstantSource:
    """A weather source returning one wind and one current for every hour and place.

    Tests that used to post a wind and current now hand this source to the API instead, so the
    plan and the route read their weather through the fetched path (SCRUM-1495).
    """

    def __init__(
        self,
        *,
        wind_from_deg: float = 90.0,
        wind_knots: float = 12.0,
        current_set_deg: float = 0.0,
        current_drift_knots: float = 0.5,
    ) -> None:
        self.wind_from_deg = wind_from_deg
        self.wind_knots = wind_knots
        self.current_set_deg = current_set_deg
        self.current_drift_knots = current_drift_knots

    def wind(
        self, model: str, latitude: float, longitude: float, start: date, end: date, mode: Mode
    ) -> object:
        times = _hours(start, end)
        return {
            "latitude": latitude,
            "longitude": longitude,
            "hourly_units": {"time": "iso8601", "wind_speed_10m": "kn", "wind_direction_10m": "°"},
            "hourly": {
                "time": times,
                "wind_speed_10m": [self.wind_knots] * len(times),
                "wind_direction_10m": [self.wind_from_deg] * len(times),
            },
        }

    def current(self, station: Station, start: date, end: date) -> object:
        times = _hours(start, end)
        return {
            "current_predictions": {
                "units": "feet, knots",
                "cp": [
                    {
                        "meanFloodDir": self.current_set_deg,
                        "meanEbbDir": self.current_set_deg,
                        "Bin": str(station.bin) if hasattr(station, "bin") else "1",
                        "Time": f"{moment[:10]} {moment[11:]}",
                        "Depth": "10",
                        "Velocity_Major": self.current_drift_knots,
                    }
                    for moment in times
                ],
            }
        }

    def tide(self, station: Station, start: date, end: date) -> object:
        return {
            "predictions": [
                {"t": f"{moment[:10]} {moment[11:]}", "v": "3.000"} for moment in _hours(start, end)
            ]
        }

    def waves(self, latitude: float, longitude: float, start: date, end: date) -> object:
        times = _hours(start, end)
        return {
            "hourly_units": {
                "time": "iso8601",
                "wave_height": "m",
                "wave_period": "s",
                "wave_direction": "°",
            },
            "hourly": {
                "time": times,
                "wave_height": [0.0] * len(times),
                "wave_period": [0.0] * len(times),
                "wave_direction": [0.0] * len(times),
            },
        }

    def wind_batch(
        self,
        model: str,
        points: Sequence[tuple[float, float]],
        start: date,
        end: date,
        mode: Mode,
    ) -> list[object | None]:
        return [self.wind(model, lat, lon, start, end, mode) for lat, lon in points]

    def waves_batch(
        self, points: Sequence[tuple[float, float]], start: date, end: date
    ) -> list[object | None]:
        return [self.waves(lat, lon, start, end) for lat, lon in points]


def fixed_weather(
    *,
    wind_from_deg: float = 90.0,
    wind_knots: float = 12.0,
    current_set_deg: float = 0.0,
    current_drift_knots: float = 0.5,
) -> ConditionsService:
    """A conditions service over the constant source, for tests that need chosen weather."""
    return ConditionsService(
        ConstantSource(
            wind_from_deg=wind_from_deg,
            wind_knots=wind_knots,
            current_set_deg=current_set_deg,
            current_drift_knots=current_drift_knots,
        ),
        clock=lambda: datetime(2026, 12, 5, 21, 30, tzinfo=UTC),
    )
