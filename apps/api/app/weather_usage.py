"""Today's upstream spend, read from the provider's own cost header (SCRUM-693).

Open-Meteo charges a weighted call per request and reports what it charged in
`X-RateLimit-Cost`. The planner records that number rather than recomputing it, so `/health` can
say what today has cost without guessing. A source that reports no cost (CO-OPS) records zero:
the counter is about the quota that is actually metered.

Rows go to their own table in the same SQLite file as the payload cache, and a failure to log is
never allowed to cost a forecast — the caller's request has already succeeded by then.
"""

from __future__ import annotations

import sqlite3
import time
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

import httpx

COST_HEADER = "x-ratelimit-cost"
_SCHEMA = """
CREATE TABLE IF NOT EXISTS weather_usage (
    at REAL NOT NULL,
    day TEXT NOT NULL,
    status INTEGER NOT NULL,
    cost REAL NOT NULL
);
"""
_INSERT = "INSERT INTO weather_usage (at, day, status, cost) VALUES (?, ?, ?, ?);"
_TODAY = "SELECT COALESCE(SUM(cost), 0) FROM weather_usage WHERE day = ?;"


def _cost(value: str | None) -> float:
    """The header as a number; a missing or unreadable one costs nothing this counter knows of."""
    if not value:
        return 0.0
    try:
        return max(0.0, float(value))
    except ValueError:
        return 0.0


def _day(at: float) -> str:
    return datetime.fromtimestamp(at, UTC).strftime("%Y-%m-%d")


class UpstreamUsage:
    """One row per upstream reply, and the UTC day's total."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connection() as connection:
            connection.execute(_SCHEMA)

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        """A connection that commits on success and always closes."""
        connection = sqlite3.connect(self.path)
        try:
            yield connection
            connection.commit()
        finally:
            connection.close()

    def record(self, response: httpx.Response) -> None:
        """Record what one reply was charged; a write that fails must not fail the request."""
        at = time.time()
        try:
            with self._connection() as connection:
                connection.execute(
                    _INSERT,
                    (at, _day(at), response.status_code, _cost(response.headers.get(COST_HEADER))),
                )
        except sqlite3.Error:
            # The forecast is already in hand; losing its cost line is the cheaper failure.
            return

    def today(self, now: float | None = None) -> float:
        """The cost recorded for the UTC day `now` falls in."""
        at = time.time() if now is None else now
        with self._connection() as connection:
            row = connection.execute(_TODAY, (_day(at),)).fetchone()
        return float(row[0]) if row is not None else 0.0
