# ruff: noqa: S101 — a test asserts.
"""The hourly caps: per address, and across all addresses."""

from feedback.api.limiter import WINDOW_SECONDS, FeedbackLimiter


class Clock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


def test_the_per_address_cap_holds_and_then_releases():
    clock = Clock()
    limiter = FeedbackLimiter(per_ip=2, global_limit=10, clock=clock)
    assert limiter.try_acquire("1.1.1.1") is None
    assert limiter.try_acquire("1.1.1.1") is None
    assert limiter.try_acquire("1.1.1.1") == int(WINDOW_SECONDS)
    assert limiter.try_acquire("2.2.2.2") is None
    clock.now = WINDOW_SECONDS
    assert limiter.try_acquire("1.1.1.1") is None


def test_the_global_cap_covers_every_address():
    limiter = FeedbackLimiter(per_ip=5, global_limit=2, clock=Clock())
    assert limiter.try_acquire("a") is None
    assert limiter.try_acquire("b") is None
    assert limiter.try_acquire("c") is not None
