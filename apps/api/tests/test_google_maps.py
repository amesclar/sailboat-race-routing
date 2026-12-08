"""The Google session: what it holds, when it renews, and how it refuses."""

from __future__ import annotations

import httpx
import pytest

from app import google_maps

EXPIRY = 4_000_000_000


def _answer(body: dict[str, object], status_code: int = 200) -> httpx.Response:
    return httpx.Response(
        status_code,
        json=body,
        request=httpx.Request("POST", google_maps.CREATE_SESSION_URL),
    )


def _fetching(body: dict[str, object], status_code: int = 200) -> object:
    """A stand-in for Google that always answers the same body."""

    def fetch(key: str) -> httpx.Response:
        return _answer(body, status_code)

    return fetch


@pytest.fixture(autouse=True)
def _forget() -> None:
    """Every test starts with no held session, so a cache hit is a fact about that test."""
    google_maps.reset()


def test_a_session_names_the_template_the_browser_fills_in(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(google_maps, "fetch", _fetching({"session": "tok", "expiry": EXPIRY}))
    held = google_maps.session("k")

    assert held.session == "tok"
    assert held.tile_url == "https://tile.googleapis.com/v1/2dtiles/{z}/{x}/{y}?session=tok"
    assert held.expires_at == EXPIRY


def test_a_session_still_in_force_is_not_bought_again(monkeypatch: pytest.MonkeyPatch) -> None:
    """Google bills the create call, and a reload is not a reason to buy a second session."""
    asked: list[str] = []

    def fetch(key: str) -> httpx.Response:
        asked.append(key)
        return _answer({"session": "tok", "expiry": EXPIRY})

    monkeypatch.setattr(google_maps, "fetch", fetch)
    google_maps.session("k")
    google_maps.session("k")

    assert asked == ["k"]


def test_a_session_without_an_expiry_is_taken_as_an_hour(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(google_maps, "fetch", _fetching({"session": "tok"}))
    assert google_maps.session("k").expires_at > 0


def test_the_request_names_the_key_and_the_satellite_imagery(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: dict[str, object] = {}

    def post(url: str, **kwargs: object) -> httpx.Response:
        seen["url"] = url
        seen.update(kwargs)
        return _answer({"session": "tok", "expiry": EXPIRY})

    monkeypatch.setattr(httpx, "post", post)
    google_maps.session("key-1")

    assert seen["url"] == google_maps.CREATE_SESSION_URL
    assert seen["params"] == {"key": "key-1"}
    assert seen["json"] == {"mapType": "satellite", "language": "en-US", "region": "US"}


def test_a_refusal_is_named_with_its_status(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(google_maps, "fetch", _fetching({}, status_code=403))
    with pytest.raises(google_maps.GoogleMapsError, match="403"):
        google_maps.session("k")


def test_an_answer_without_a_token_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(google_maps, "fetch", _fetching({"expiry": EXPIRY}))
    with pytest.raises(google_maps.GoogleMapsError, match="without a token"):
        google_maps.session("k")
