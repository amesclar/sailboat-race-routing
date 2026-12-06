"""The SQLite payload cache conditions are served from (SCRUM-693).

The package owns the table mechanics; this module names the planner's table, its exact key and
its lifetime. The key carries the coordinates the request used, unrounded, because the planner
samples route nodes and station positions that are not grid cells — two points a metre apart are
two questions, and a cache that rounded them would answer one with the other's weather.

The file lives beside `app.db` on the same volume (`weather_cache.db`), or wherever
`CONDITIONS_CACHE_PATH` points. A memory database has no file to put beside it, so the cache is
off there, which is also what keeps the tests off the disk.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from weather_core.cache.protocol import ForecastCache
from weather_core.cache.sqlite import SqlitePayloadCache, TableSpec

# Half an hour: a condition request is cheap to repeat within a plan, and a model run changes on
# the hour at the soonest.
TTL_SECONDS = 1800.0
SPEC = TableSpec(
    "weather_payload_cache",
    ("kind", "detail", "latitude", "longitude", "start", "end", "mode"),
    ttl_seconds=TTL_SECONDS,
)
_SCHEMA = f"""
CREATE TABLE IF NOT EXISTS {SPEC.table} (
    kind TEXT NOT NULL,
    detail TEXT NOT NULL,
    latitude REAL NOT NULL,
    longitude REAL NOT NULL,
    start TEXT NOT NULL,
    end TEXT NOT NULL,
    mode TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    cached_at REAL NOT NULL,
    expires_at REAL NOT NULL,
    PRIMARY KEY (kind, detail, latitude, longitude, start, end, mode)
);
"""


def default_cache_path(database_url: str) -> Path | None:
    """The cache file beside a SQLite database, or None when there is no file to sit beside."""
    prefix = "sqlite:///"
    if not database_url.startswith(prefix) or ":memory:" in database_url:
        return None
    return Path(database_url[len(prefix) :]).with_name("weather_cache.db")


class WeatherCache:
    """One table of source payloads, keyed exactly and expired by the package's TTL."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connection() as connection:
            connection.execute(_SCHEMA)

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        """A connection that commits on success and always closes, unlike sqlite3's own context."""
        connection = sqlite3.connect(self.path)
        try:
            yield connection
            connection.commit()
        finally:
            connection.close()

    def entry(
        self,
        *,
        kind: str,
        detail: str,
        latitude: float,
        longitude: float,
        start: str,
        end: str,
        mode: str,
    ) -> ForecastCache:
        """The cache row for one exact question."""
        return SqlitePayloadCache(
            self._connection,
            SPEC,
            {
                "kind": kind,
                "detail": detail,
                "latitude": latitude,
                "longitude": longitude,
                "start": start,
                "end": end,
                "mode": mode,
            },
        )
