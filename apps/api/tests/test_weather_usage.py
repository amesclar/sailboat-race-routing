"""The upstream spend counter: the provider's cost header, today's total and a safe failure."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from pathlib import Path

import httpx
import pytest

from app.weather_usage import UpstreamUsage


def _reply(status: int = 200, cost: str | None = None) -> httpx.Response:
    headers = {} if cost is None else {"x-ratelimit-cost": cost}
    return httpx.Response(status, headers=headers, request=httpx.Request("GET", "https://x.test"))


def test_the_days_cost_is_the_sum_of_what_the_provider_charged(tmp_path: Path) -> None:
    usage = UpstreamUsage(tmp_path / "usage.db")
    usage.record(_reply(cost="3.5"))
    usage.record(_reply(status=503, cost="1"))

    assert usage.today() == 4.5


def test_a_missing_or_unreadable_cost_is_zero(tmp_path: Path) -> None:
    usage = UpstreamUsage(tmp_path / "usage.db")
    usage.record(_reply())
    usage.record(_reply(cost="lots"))
    usage.record(_reply(cost="-2"))

    assert usage.today() == 0.0


def test_another_day_is_not_todays_spend(tmp_path: Path) -> None:
    usage = UpstreamUsage(tmp_path / "usage.db")
    usage.record(_reply(cost="2"))

    assert usage.today(now=0.0) == 0.0


def test_a_write_that_fails_does_not_fail_the_request(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    usage = UpstreamUsage(tmp_path / "usage.db")

    def locked() -> Iterator[sqlite3.Connection]:
        raise sqlite3.OperationalError("database is locked")

    monkeypatch.setattr(usage, "_connection", locked)
    usage.record(_reply(cost="1"))

    assert UpstreamUsage(tmp_path / "usage.db").today() == 0.0
