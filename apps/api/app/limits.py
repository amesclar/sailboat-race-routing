"""What the planner will not evaluate: one address's minute, the day's runs, and a job's size.

The service is free to run and has no login, so it bounds itself instead of trusting a caller.
Every bound is a setting with a default (`PLAN_REQUESTS_PER_MINUTE`, `PLAN_RUNS_PER_DAY`,
`PLAN_MAX_MARKS`), every refusal names the setting it came from and, where there is one, the wait
before the next request is allowed.

The count lives in the database rather than in the process: a restart is not a way to plan a whole
day of runs again, and a second worker sees the same rows. The table is the limiter's own and is
created here rather than in `app/models.py`, because nothing reads it as a domain object: one row
per admitted plan, pruned on every write, so it holds a few days at most.
"""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import Engine, text

_SCHEMA = """
CREATE TABLE IF NOT EXISTS plan_requests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    address TEXT NOT NULL,
    minute TEXT NOT NULL,
    day TEXT NOT NULL
)
"""
_INDEX = "CREATE INDEX IF NOT EXISTS plan_requests_address ON plan_requests (address, minute)"
_PRUNE = "DELETE FROM plan_requests WHERE day < :cutoff"
_ASSIGN = "INSERT INTO plan_requests (address, minute, day) VALUES (:address, :minute, :day)"
_MINUTE = """
SELECT COUNT(*) FROM plan_requests WHERE address = :address AND minute = :minute
"""
_DAY = "SELECT COUNT(*) FROM plan_requests WHERE day = :day"
# Two days is enough for the minute window and the day cap, and short enough that the table is a
# handful of rows rather than a log: nothing reads this table as a history of anything.
KEEP_DAYS = 2


@dataclass
class PlanRefused(Exception):
    """A plan the service will not evaluate, with the sentence it says and the wait it names."""

    message: str
    retry_after: int | None = None


class PlanLimiter:
    """The per-address minute, the daily cap and the largest course a plan will take."""

    def __init__(
        self,
        engine: Engine,
        *,
        per_minute: int,
        per_day: int,
        max_marks: int,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self.engine = engine
        self.per_minute = per_minute
        self.per_day = per_day
        self.max_marks = max_marks
        # Tests pass a fixed clock rather than waiting a minute; the process uses the real one.
        self.clock = clock
        with engine.begin() as connection:
            connection.execute(text(_SCHEMA))
            connection.execute(text(_INDEX))

    def job_size_refusal(self, marks: int) -> str | None:
        """The sentence for a course larger than `PLAN_MAX_MARKS`, or None when it fits."""
        if marks <= self.max_marks:
            return None
        return (
            f"PLAN_MAX_MARKS is {self.max_marks} and this course has {marks} marks; a plan is "
            "one job, so a longer course is refused rather than searched"
        )

    def admit(self, address: str) -> None:
        """Record one plan for this address, or refuse it and say when the next is allowed.

        Both counts are read from the table inside the same transaction, so two requests racing
        each other cannot both pass a limit of one: the second sees the first's row.
        """
        now = self.clock().astimezone(UTC)
        minute = now.strftime("%Y-%m-%dT%H:%M")
        day = minute[:10]
        cutoff = (now - timedelta(days=KEEP_DAYS)).strftime("%Y-%m-%d")
        with self.engine.begin() as connection:
            connection.execute(text(_PRUNE), {"cutoff": cutoff})
            used: int = connection.execute(
                text(_MINUTE), {"address": address, "minute": minute}
            ).scalar_one()
            if used >= self.per_minute:
                wait = 60 - now.second
                raise PlanRefused(
                    f"PLAN_REQUESTS_PER_MINUTE is {self.per_minute}; this address has planned "
                    f"{used} time(s) this minute, and the next plan is allowed in {wait} s",
                    retry_after=wait,
                )
            today: int = connection.execute(text(_DAY), {"day": day}).scalar_one()
            if today >= self.per_day:
                midnight = now.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(
                    days=1
                )
                raise PlanRefused(
                    f"PLAN_RUNS_PER_DAY is {self.per_day}; {today} plans have been made today, "
                    f"and the cap is per UTC day, so the next is allowed in "
                    f"{int((midnight - now).total_seconds())} s",
                    retry_after=int((midnight - now).total_seconds()),
                )
            connection.execute(text(_ASSIGN), {"address": address, "minute": minute, "day": day})


_TILE_SCHEMA = """
CREATE TABLE IF NOT EXISTS chart_tile_requests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    address TEXT NOT NULL,
    minute TEXT NOT NULL
)
"""
_TILE_INDEX = (
    "CREATE INDEX IF NOT EXISTS chart_tile_requests_address "
    "ON chart_tile_requests (address, minute)"
)
_TILE_PRUNE = "DELETE FROM chart_tile_requests WHERE minute < :cutoff"
_TILE_COUNT = (
    "SELECT COUNT(*) FROM chart_tile_requests WHERE address = :address AND minute = :minute"
)
_TILE_ASSIGN = "INSERT INTO chart_tile_requests (address, minute) VALUES (:address, :minute)"


class TileLimiter:
    """One address's minute on the chart tile route (SCRUM-712).

    A map asks for dozens of tiles as it settles, so this cap is deliberately far above the plan
    cap (`CHART_TILE_REQUESTS_PER_MINUTE`, 600): it exists to stop a loop asking the Canadian
    service for a chart a thousand times, not to make panning feel broken. The count is a row in its
    own table rather than in the process, for the same reason the plan count is: a restart, or a
    second worker, does not hand out a fresh minute.
    """

    def __init__(
        self,
        engine: Engine,
        *,
        per_minute: int,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self.engine = engine
        self.per_minute = per_minute
        self.clock = clock
        with engine.begin() as connection:
            connection.execute(text(_TILE_SCHEMA))
            connection.execute(text(_TILE_INDEX))

    def admit(self, address: str) -> None:
        """Record one tile for this address, or refuse it and say when the next is allowed."""
        now = self.clock().astimezone(UTC)
        minute = now.strftime("%Y-%m-%dT%H:%M")
        with self.engine.begin() as connection:
            # Only this minute can be counted, so the table holds a minute of tiles per address and
            # nothing else: a prune on every write keeps it that way without a scheduled job.
            connection.execute(text(_TILE_PRUNE), {"cutoff": minute})
            used: int = connection.execute(
                text(_TILE_COUNT), {"address": address, "minute": minute}
            ).scalar_one()
            if used >= self.per_minute:
                wait = 60 - now.second
                raise PlanRefused(
                    f"CHART_TILE_REQUESTS_PER_MINUTE is {self.per_minute}; this address has asked "
                    f"for {used} chart tile(s) this minute, and the next is allowed in {wait} s",
                    retry_after=wait,
                )
            connection.execute(text(_TILE_ASSIGN), {"address": address, "minute": minute})
