"""The chart tile route: the request it builds, the bound it keeps and the refusals it says."""

from __future__ import annotations

from collections.abc import Iterator
from typing import cast

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import chart_api
from app.config import Settings
from app.limits import PlanRefused
from app.main import create_app

TILE = "/v1/chart/tiles/chs_chart/0/0/0.png"


@pytest.fixture
def client() -> Iterator[TestClient]:
    application = create_app(
        Settings(environment="test", chart_tile_requests_per_minute=2),
        url="sqlite:///:memory:",
    )
    with TestClient(application) as client:
        yield client
    application.state.session_factory.kw["bind"].dispose()


def _png(url: str = "https://example.test") -> httpx.Response:
    return httpx.Response(
        200,
        headers={"content-type": "image/png"},
        content=b"\x89PNG\r\n\x1a\n",
        request=httpx.Request("GET", url),
    )


def test_a_tile_comes_back_as_a_cached_png(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    asked: list[str] = []

    def answer(url: str) -> httpx.Response:
        asked.append(url)
        return _png(url)

    monkeypatch.setattr(chart_api, "fetch", answer)
    response = client.get("/v1/chart/tiles/chs_chart/10/162/354.png")
    assert response.status_code == 200
    assert response.headers["content-type"] == "image/png"
    assert response.headers["cache-control"] == chart_api.TILE_CACHE_CONTROL
    assert response.content.startswith(b"\x89PNG")
    assert asked[0].startswith("https://egisp.dfo-mpo.gc.ca/")
    assert "crs=CRS%3A84" in asked[0]


def test_the_fetch_asks_http_with_the_route_s_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    """The real fetch is one call, with a timeout and a user agent: a hung service holds no tile."""
    seen: dict[str, object] = {}

    def get(url: str, timeout: float, headers: dict[str, str]) -> httpx.Response:
        seen.update({"url": url, "timeout": timeout, "headers": headers})
        return _png(url)

    monkeypatch.setattr("httpx.get", get)
    answer = chart_api.fetch("https://example.test/tile")
    assert answer.status_code == 200
    assert seen == {
        "url": "https://example.test/tile",
        "timeout": chart_api.TIMEOUT_SECONDS,
        "headers": {"User-Agent": chart_api.USER_AGENT},
    }


def test_a_source_outside_the_table_is_refused_by_name(client: TestClient) -> None:
    response = client.get("/v1/chart/tiles/google/0/0/0.png")
    assert response.status_code == 404
    assert "no chart source named 'google'" in response.json()["detail"]


def test_a_tile_outside_the_grid_is_refused_by_name(client: TestClient) -> None:
    response = client.get("/v1/chart/tiles/chs_chart/25/0/0.png")
    assert response.status_code == 404
    assert "zoom 25" in response.json()["detail"]


def test_an_unreachable_service_is_a_named_502(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(url: str) -> httpx.Response:
        raise httpx.ConnectError("no route to host")

    monkeypatch.setattr(chart_api, "fetch", fail)
    response = client.get(TILE)
    assert response.status_code == 502
    assert "could not be reached" in response.json()["detail"]


def test_an_upstream_error_is_a_named_502(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        chart_api,
        "fetch",
        lambda url: httpx.Response(500, request=httpx.Request("GET", url)),
    )
    response = client.get(TILE)
    assert response.status_code == 502
    assert "answered 500" in response.json()["detail"]


def test_an_answer_that_is_not_an_image_is_a_named_502(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        chart_api,
        "fetch",
        lambda url: httpx.Response(
            200,
            headers={"content-type": "text/xml"},
            content=b"<",
            request=httpx.Request("GET", url),
        ),
    )
    response = client.get(TILE)
    assert response.status_code == 502
    assert "text/xml rather than an image" in response.json()["detail"]


def test_an_answer_with_no_content_type_is_a_named_502(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        chart_api,
        "fetch",
        lambda url: httpx.Response(200, content=b"<", request=httpx.Request("GET", url)),
    )
    response = client.get(TILE)
    assert response.status_code == 502
    assert "no content type rather than an image" in response.json()["detail"]


def test_one_address_gets_a_tile_minute_of_its_own(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The cap counts the caller the proxy reports, and a second address starts with its own."""
    monkeypatch.setattr(chart_api, "fetch", lambda url: _png(url))
    headers = {"x-forwarded-for": "203.0.113.7, 10.0.0.1"}
    assert client.get(TILE, headers=headers).status_code == 200
    assert client.get(TILE, headers=headers).status_code == 200
    refused = client.get(TILE, headers=headers)
    assert refused.status_code == 429
    assert "CHART_TILE_REQUESTS_PER_MINUTE is 2" in refused.json()["detail"]
    assert int(refused.headers["retry-after"]) > 0
    assert client.get(TILE, headers={"x-forwarded-for": "198.51.100.9"}).status_code == 200


def test_a_refusal_without_a_wait_still_answers_429(client: TestClient) -> None:
    """The header is only there when the limiter can name a wait; the status is the refusal."""

    class Refuser:
        def admit(self, address: str) -> None:
            raise PlanRefused("CHART_TILE_REQUESTS_PER_MINUTE is 0")

    cast(FastAPI, client.app).state.tile_limiter = Refuser()
    response = client.get(TILE)
    assert response.status_code == 429
    assert "retry-after" not in response.headers
