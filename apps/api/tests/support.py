"""Shared setup for the API tests (SCRUM-960): a polar the crew uploaded

No polar ships any more, so a test that needs a table posts it the way the crew does. The table is
the same generic J/120 grid the app used to seed, so a test that reads a speed still reads the
number it always read.
"""

from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient

from app.polars import GENERIC_J120_SOURCE, generic_j120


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
