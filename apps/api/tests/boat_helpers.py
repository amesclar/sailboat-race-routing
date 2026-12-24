"""Test helpers for the boat-type link and the tuning fields (SCRUM-1206)."""

from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient


def boat_type_id(
    client: TestClient, hull: str = "J/120", dims: dict[str, Any] | None = None
) -> int:
    """The stored boat type of this name, made (with no polar table) when none exists."""
    for entry in client.get("/v1/boat-types").json():
        if " ".join(str(entry["name"]).split()).casefold() == " ".join(hull.split()).casefold():
            return int(entry["id"])
    body: dict[str, Any] = {"name": hull}
    if dims:
        body.update(dims)
    response = client.post("/v1/boat-types", json=body)
    assert response.status_code == 201, response.text
    return int(response.json()["id"])


def add_boat(
    client: TestClient,
    name: str = "Margaret II",
    hull: str = "J/120",
    *,
    dims: dict[str, Any] | None = None,
    **extra: object,
) -> dict[str, Any]:
    """Create a boat linked to its boat type, with any extra fields in the body."""
    body: dict[str, Any] = {"name": name, "boat_type_id": boat_type_id(client, hull, dims)}
    body.update(extra)
    response = client.post("/v1/boats", json=body)
    assert response.status_code == 201, response.text
    return dict(response.json())
