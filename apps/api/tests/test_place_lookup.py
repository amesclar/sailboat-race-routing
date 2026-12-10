"""The place lookup (SCRUM-954): Nominatim asked with its policy kept, the rows read as places, and
the route's named failure where the service cannot answer."""

from __future__ import annotations

import time
from collections.abc import Iterator
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

from app import geocode
from app.config import Settings
from app.main import create_app

PORTLAND: list[dict[str, Any]] = [
    {
        "name": "Portland",
        "display_name": "Portland, Multnomah County, Oregon, United States",
        "lat": "45.5202471",
        "lon": "-122.674194",
        "address": {"county": "Multnomah County", "state": "Oregon", "country": "United States"},
    },
    {
        "name": "Portland",
        "display_name": "Portland, Victoria, Australia",
        "lat": "-38.3475",
        "lon": "141.6042",
        "address": {"state": "Victoria", "country": "Australia"},
    },
]


@pytest.fixture(autouse=True)
def _fresh() -> Iterator[None]:
    """Each test starts with no held answer and no ask in the last second."""
    geocode._cache.clear()
    geocode._last = float("-inf")
    yield
    geocode._cache.clear()
    geocode._last = float("-inf")


@pytest.fixture
def client() -> Iterator[TestClient]:
    application = create_app(Settings(environment="test"), url="sqlite:///:memory:")
    with TestClient(application) as client:
        yield client
    application.state.session_factory.kw["bind"].dispose()


class Answered:
    """A stand-in for `geocode.fetch` that records the ask and answers it."""

    def __init__(self, rows: object = None, *, status: int = 200) -> None:
        self.rows = PORTLAND if rows is None else rows
        self.status = status
        self.asked: list[dict[str, Any]] = []

    def __call__(self, url: str, params: dict[str, str | int]) -> httpx.Response:
        self.asked.append({"url": url, **params})
        if self.status == 200:
            return httpx.Response(200, json=self.rows)
        return httpx.Response(self.status, text="refused")


def test_the_route_names_a_place_with_its_region_and_country(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    answer = Answered()
    monkeypatch.setattr(geocode, "fetch", answer)

    response = client.get("/v1/place-lookup", params={"q": "Portland"})

    assert response.status_code == 200, response.text
    assert response.json() == [
        {
            "name": "Portland",
            "region": "Oregon",
            "country": "United States",
            "latitude": 45.5202471,
            "longitude": -122.674194,
        },
        {
            "name": "Portland",
            "region": "Victoria",
            "country": "Australia",
            "latitude": -38.3475,
            "longitude": 141.6042,
        },
    ]
    # The ask is the one Nominatim documents, and the words are trimmed and joined.
    assert answer.asked == [
        {
            "url": geocode.NOMINATIM_URL,
            "q": "Portland",
            "format": "jsonv2",
            "addressdetails": 1,
            "limit": geocode.LIMIT,
        }
    ]


def test_the_ask_carries_the_agent_the_policy_asks_for(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: dict[str, Any] = {}

    def fake_get(url: str, **kwargs: object) -> httpx.Response:
        seen.update(url=url, **kwargs)
        return httpx.Response(200, json=PORTLAND)

    monkeypatch.setattr(httpx, "get", fake_get)

    geocode.lookup("Portland")

    assert seen["url"] == geocode.NOMINATIM_URL
    assert str(seen["headers"]["User-Agent"]).startswith("sailboat-race-routing")
    assert seen["headers"]["Accept-Language"] == "en"
    assert seen["timeout"] == geocode.TIMEOUT_SECONDS


def test_a_word_too_short_to_ask_is_refused(client: TestClient) -> None:
    response = client.get("/v1/place-lookup", params={"q": "a"})

    assert response.status_code == 422, response.text


def test_a_lookup_that_cannot_be_reached_is_a_named_502(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def down(url: str, params: dict[str, str | int]) -> httpx.Response:
        raise httpx.ConnectError("the network is away")

    monkeypatch.setattr(geocode, "fetch", down)

    response = client.get("/v1/place-lookup", params={"q": "Portland"})

    assert response.status_code == 502, response.text
    assert "could not be reached: the network is away" in response.json()["detail"]


def test_an_upstream_refusal_is_a_named_502(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(geocode, "fetch", Answered(status=429))

    response = client.get("/v1/place-lookup", params={"q": "Portland"})

    assert response.status_code == 502, response.text
    assert "answered 429" in response.json()["detail"]


def test_an_answer_that_is_not_json_is_a_named_502(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def not_json(url: str, params: dict[str, str | int]) -> httpx.Response:
        return httpx.Response(200, text="<html>not a list</html>")

    monkeypatch.setattr(geocode, "fetch", not_json)

    response = client.get("/v1/place-lookup", params={"q": "Portland"})

    assert response.status_code == 502, response.text
    assert "not JSON" in response.json()["detail"]


def test_an_answer_that_is_not_a_list_is_a_named_502(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(geocode, "fetch", Answered({"error": "nothing here"}))

    response = client.get("/v1/place-lookup", params={"q": "Portland"})

    assert response.status_code == 502, response.text
    assert "not a list" in response.json()["detail"]


def test_a_row_without_a_point_is_dropped(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    answer = Answered(
        [
            PORTLAND[0],
            "not a row",
            {"name": "Somewhere", "lat": "north", "lon": "west"},
            {"lat": "1.5", "lon": "2.5"},
            {"display_name": "", "lat": "1.5", "lon": "2.5"},
            # The display name is the fallback name, and a row with no address keeps what it has.
            {"display_name": "Peapod Rocks, Washington, United States", "lat": 47.5, "lon": -122.5},
        ]
    )
    monkeypatch.setattr(geocode, "fetch", answer)

    response = client.get("/v1/place-lookup", params={"q": "Portland"})

    assert response.status_code == 200, response.text
    assert response.json() == [
        {
            "name": "Portland",
            "region": "Oregon",
            "country": "United States",
            "latitude": 45.5202471,
            "longitude": -122.674194,
        },
        {
            "name": "Peapod Rocks",
            "region": "",
            "country": "",
            "latitude": 47.5,
            "longitude": -122.5,
        },
    ]


def test_the_same_words_are_not_asked_twice(monkeypatch: pytest.MonkeyPatch) -> None:
    answer = Answered()
    monkeypatch.setattr(geocode, "fetch", answer)

    first = geocode.lookup("Portland")
    again = geocode.lookup("  portland  ")

    assert len(answer.asked) == 1
    assert again == first


def test_an_answer_older_than_the_hold_is_asked_again(monkeypatch: pytest.MonkeyPatch) -> None:
    answer = Answered()
    monkeypatch.setattr(geocode, "fetch", answer)
    geocode._cache["portland"] = geocode._Held(
        at=time.monotonic() - geocode.CACHE_SECONDS - 1,
        places=[],
    )

    places = geocode.lookup("Portland")

    assert len(answer.asked) == 1
    assert [place.name for place in places] == ["Portland", "Portland"]


def test_the_policy_second_is_held_between_asks(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(geocode, "fetch", Answered())
    slept: list[float] = []
    monkeypatch.setattr(time, "sleep", slept.append)
    geocode._last = time.monotonic()

    geocode.lookup("Portland")

    assert len(slept) == 1
    assert 0 < slept[0] <= geocode.MIN_SECONDS
