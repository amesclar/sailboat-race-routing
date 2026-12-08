"""`GET /v1/map/google-session`: what the browser draws Google's imagery with (SCRUM-822)."""

from __future__ import annotations

from collections.abc import Iterator

import httpx
import pytest
from fastapi.testclient import TestClient

from app import google_maps
from app.config import Settings
from app.main import create_app

SESSION = "/v1/map/google-session"
EXPIRY = 4_000_000_000


@pytest.fixture(autouse=True)
def _forget() -> None:
    google_maps.reset()


def _client(**settings: object) -> tuple[TestClient, object]:
    application = create_app(
        Settings(environment="test", **settings),  # type: ignore[arg-type]
        url="sqlite:///:memory:",
    )
    return TestClient(application), application


@pytest.fixture
def configured(monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    """A deployment with a key, whose Google answer is this test's, not Google's."""
    monkeypatch.setattr(
        google_maps,
        "fetch",
        lambda key: httpx.Response(
            200,
            json={"session": "tok-1", "expiry": EXPIRY},
            request=httpx.Request("POST", google_maps.CREATE_SESSION_URL),
        ),
    )
    client, application = _client(google_maps_key="key-1")
    with client as running:
        yield running
    application.state.session_factory.kw["bind"].dispose()  # type: ignore[attr-defined]


def test_without_a_key_the_route_names_what_is_missing() -> None:
    """The row says why it cannot draw rather than drawing an empty chart."""
    client, application = _client()
    with client as running:
        answer = running.get(SESSION)
    assert answer.status_code == 503
    assert "GCP_MAP_KEY" in answer.json()["detail"]
    application.state.session_factory.kw["bind"].dispose()  # type: ignore[attr-defined]


def test_with_a_key_the_route_returns_the_template_the_session_named(
    configured: TestClient,
) -> None:
    body = configured.get(SESSION).json()

    assert body["session"] == "tok-1"
    assert body["tile_url"] == "https://tile.googleapis.com/v1/2dtiles/{z}/{x}/{y}?session=tok-1"
    assert body["expiry"] == EXPIRY
    assert body["attribution"] == "© Google"


def test_a_google_refusal_is_a_named_502(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        google_maps,
        "fetch",
        lambda key: httpx.Response(
            429,
            json={},
            request=httpx.Request("POST", google_maps.CREATE_SESSION_URL),
        ),
    )
    client, application = _client(google_maps_key="key-1")
    with client as running:
        answer = running.get(SESSION)
    assert answer.status_code == 502
    assert "429" in answer.json()["detail"]
    application.state.session_factory.kw["bind"].dispose()  # type: ignore[attr-defined]
