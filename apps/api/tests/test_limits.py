"""The planner's own bounds: one address's minute, the day's runs and a job's size."""

from datetime import UTC, datetime, timedelta

import pytest

from app.db import build_engine
from app.limits import PlanLimiter, PlanRefused, TileLimiter, is_work_path

MOMENT = datetime(2026, 12, 5, 21, 30, 20, tzinfo=UTC)


class Clock:
    """A clock a test moves, so a minute can pass without waiting for one."""

    def __init__(self, moment: datetime) -> None:
        self.moment = moment

    def __call__(self) -> datetime:
        return self.moment


def _limiter(
    clock: Clock, *, per_minute: int = 2, per_day: int = 10, max_marks: int = 4
) -> PlanLimiter:
    """A limiter on its own memory database, reading the test's clock."""
    return PlanLimiter(
        build_engine("sqlite:///:memory:"),
        per_minute=per_minute,
        per_day=per_day,
        max_marks=max_marks,
        clock=clock,
    )


def test_the_same_address_plans_once_a_minute() -> None:
    """The count is a row, not process memory, so a restart is not a fresh minute."""
    limiter = _limiter(Clock(MOMENT), per_minute=1)
    limiter.admit("203.0.113.7")

    with pytest.raises(PlanRefused, match="PLAN_REQUESTS_PER_MINUTE is 1"):
        limiter.admit("203.0.113.7")


def test_the_refusal_names_the_wait_to_the_next_minute() -> None:
    """A 429 without a wait is a caller that retries in a loop until the minute turns."""
    limiter = _limiter(Clock(MOMENT), per_minute=1)
    limiter.admit("203.0.113.7")

    with pytest.raises(PlanRefused) as refused:
        limiter.admit("203.0.113.7")

    assert refused.value.retry_after == 40


def test_another_address_has_its_own_minute() -> None:
    """A club's crew on one address does not spend another club's minute."""
    limiter = _limiter(Clock(MOMENT), per_minute=1)
    limiter.admit("203.0.113.7")
    limiter.admit("203.0.113.8")


def test_the_next_minute_is_a_fresh_count() -> None:
    clock = Clock(MOMENT)
    limiter = _limiter(clock, per_minute=1)
    limiter.admit("203.0.113.7")

    clock.moment = MOMENT + timedelta(minutes=1)
    limiter.admit("203.0.113.7")


def test_the_day_cap_counts_every_address() -> None:
    """The day is the service's own last line on cost, so it is not an address's."""
    limiter = _limiter(Clock(MOMENT), per_minute=10, per_day=2)
    limiter.admit("203.0.113.7")
    limiter.admit("203.0.113.8")

    with pytest.raises(PlanRefused, match="PLAN_RUNS_PER_DAY is 2"):
        limiter.admit("203.0.113.9")


def test_saving_a_plan_counts_as_work() -> None:
    """Saving evaluates the leg, so it spends the same minute a plan does (SCRUM-839)."""
    assert is_work_path("/v1/legs/5/plans/saved")
    assert is_work_path("/v1/legs/5/plans")
    assert not is_work_path("/v1/legs/5/plans/saved" + "/extra")
    # Reading a saved plan back renders stored numbers: no evaluation, so no work.
    assert not is_work_path("/v1/saved-plans/5/gpx")


def test_a_course_past_the_job_size_is_named_with_its_count() -> None:
    limiter = _limiter(Clock(MOMENT), max_marks=4)

    assert limiter.job_size_refusal(4) is None
    message = limiter.job_size_refusal(5)

    assert message is not None
    assert "PLAN_MAX_MARKS is 4" in message
    assert "5 marks" in message


def test_a_chart_tile_minute_is_its_own_counter() -> None:
    """A map settling must not spend a crew's planning budget (SCRUM-712)."""
    limiter = TileLimiter(build_engine("sqlite:///:memory:"), per_minute=1, clock=Clock(MOMENT))

    limiter.admit("203.0.113.7")
    with pytest.raises(PlanRefused, match="CHART_TILE_REQUESTS_PER_MINUTE is 1"):
        limiter.admit("203.0.113.7")


def test_a_chart_tile_minute_passes_and_the_old_rows_go() -> None:
    clock = Clock(MOMENT)
    limiter = TileLimiter(build_engine("sqlite:///:memory:"), per_minute=1, clock=clock)
    limiter.admit("203.0.113.7")

    clock.moment = MOMENT + timedelta(minutes=1)
    limiter.admit("203.0.113.7")
