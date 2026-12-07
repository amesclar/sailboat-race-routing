"""The gate on work routes and on request bodies (SCRUM-667).

The middleware is exercised on a small application of its own, so these tests say what it decides
without a course, a polar or a database row in the way; the real routes are covered by their own
suites, which now run through it.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from typing import cast

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from starlette.types import Receive, Scope, Send

from app import limits
from app.db import build_engine
from app.limits import PlanLimiter, WorkLimiter, allowance_headers

MOMENT = datetime(2026, 12, 7, 21, 30, 20, tzinfo=UTC)


class Clock:
    """A clock a test moves, so a minute can pass without waiting for one."""

    def __init__(self, moment: datetime) -> None:
        self.moment = moment

    def __call__(self) -> datetime:
        return self.moment


def _client(*, per_minute: int = 2, max_bytes: int = 1024) -> TestClient:
    """A two-route application behind the middleware: one work route, one write that is not one."""
    app = FastAPI()
    app.add_middleware(
        WorkLimiter,
        limiter=PlanLimiter(
            build_engine("sqlite:///:memory:"),
            per_minute=per_minute,
            per_day=10,
            max_marks=10,
            clock=Clock(MOMENT),
        ),
        max_bytes=max_bytes,
    )

    @app.post("/v1/legs/7/plans")
    def plan() -> dict[str, bool]:
        return {"planned": True}

    @app.post("/v1/boats/3/polar-sets/import")
    def import_polar() -> dict[str, bool]:
        return {"imported": True}

    @app.get("/health")
    def health() -> dict[str, bool]:
        return {"ok": True}

    return TestClient(app)


def test_an_admitted_plan_says_what_is_left_of_the_minute_and_the_day() -> None:
    """The headers are the allowance the limiter just computed, not a second guess at it."""
    response = _client(per_minute=2).post("/v1/legs/7/plans")

    assert response.status_code == 200
    assert response.headers["X-RateLimit-Limit"] == "2"
    assert response.headers["X-RateLimit-Remaining"] == "1"
    assert response.headers["X-RateLimit-Reset"] == "40"
    assert response.headers["X-RateLimit-Day-Limit"] == "10"
    assert response.headers["X-RateLimit-Day-Remaining"] == "9"


def test_a_second_plan_in_the_same_minute_is_a_429_with_a_wait() -> None:
    """The refusal is the limiter's own sentence, with the wait a caller needs to obey."""
    client = _client(per_minute=1)
    client.post("/v1/legs/7/plans")

    refused = client.post("/v1/legs/7/plans")

    assert refused.status_code == 429
    assert "PLAN_REQUESTS_PER_MINUTE is 1" in refused.json()["detail"]
    assert refused.headers["Retry-After"] == "40"
    assert refused.headers["X-RateLimit-Remaining"] == "0"


@pytest.mark.parametrize(
    "path",
    [
        "/v1/legs/7/plans.pdf",
        "/v1/legs/7/plans.csv",
        "/v1/legs/7/plans/gpx",
        "/v1/legs/7/routes",
        "/v1/legs/7/routes/gpx",
        "/v1/legs/7/validation",
        "/v1/documents/extract",
    ],
)
def test_every_route_that_creates_work_spends_the_same_minute(path: str) -> None:
    """A route that creates work cannot be the one that forgot to be counted."""
    assert limits.is_work_path(path)


def test_a_read_and_a_write_that_creates_no_work_are_not_counted() -> None:
    """Reading the health key, or storing a boat, must not spend a crew's planning minute."""
    assert not limits.is_work_path("/v1/health")
    assert not limits.is_work_path("/v1/boats/3/polar-sets/import")

    client = _client(per_minute=1)
    client.post("/v1/boats/3/polar-sets/import")
    client.post("/v1/boats/3/polar-sets/import")

    admitted = client.post("/v1/legs/7/plans")
    assert admitted.status_code == 200


def test_a_body_over_the_cap_is_refused_before_it_is_read() -> None:
    """The polar import is the body a caller sizes, and it is refused rather than buffered."""
    response = _client(max_bytes=128).post("/v1/boats/3/polar-sets/import", content=b"x" * 200)

    assert response.status_code == 413
    assert "MAX_REQUEST_BYTES is 128" in response.json()["detail"]
    assert "carries 200 bytes" in response.json()["detail"]


def test_a_body_within_the_cap_reaches_the_route() -> None:
    response = _client(max_bytes=128).post("/v1/boats/3/polar-sets/import", content=b"x" * 8)

    assert response.status_code == 200


def test_a_request_that_declares_no_length_is_not_refused_for_one_it_did_not_declare() -> None:
    """A chunked upload declares no size; it is read, and the route's own limits decide."""
    assert limits._length({}) == 0
    assert limits._length({"content-length": "not a number"}) == 0
    assert limits._length({"content-length": "12"}) == 12


def test_the_middleware_passes_a_scope_that_is_not_http_through() -> None:
    """A lifespan or websocket event is not a request, so it is not counted as one."""
    seen: list[str] = []

    async def app(scope: Scope, _receive: Receive, _send: Send) -> None:
        seen.append(scope["type"])

    middleware = WorkLimiter(
        app,
        limiter=PlanLimiter(
            build_engine("sqlite:///:memory:"),
            per_minute=1,
            per_day=1,
            max_marks=1,
            clock=Clock(MOMENT),
        ),
        max_bytes=10,
    )
    asyncio.run(middleware({"type": "lifespan"}, cast(Receive, None), cast(Send, None)))

    assert seen == ["lifespan"]


def test_the_allowance_headers_name_the_settings_they_come_from() -> None:
    """A caller should not have to read the code to learn what `6` means."""
    allowance = limits.Allowance(
        limit=6, remaining=5, reset_seconds=40, day_limit=100, day_remaining=99
    )

    assert allowance_headers(allowance) == {
        "X-RateLimit-Limit": "6",
        "X-RateLimit-Remaining": "5",
        "X-RateLimit-Reset": "40",
        "X-RateLimit-Day-Limit": "100",
        "X-RateLimit-Day-Remaining": "99",
    }
