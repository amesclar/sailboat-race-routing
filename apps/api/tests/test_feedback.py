"""The vendored feedback endpoint, mounted where its dialog posts (SCRUM-650).

The tool's own suite is copied beside it and run by the tools workflow; these two tests cover the
wiring this repository is responsible for: the path, and what an unconfigured deployment answers.
"""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app

REQUIRED = ("JIRA_BASE_URL", "JIRA_EMAIL", "JIRA_API_TOKEN", "JIRA_FEEDBACK_PROJECT")


@pytest.fixture
def unconfigured(monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    """The app as a fresh clone runs it: no tracker credentials in the environment.

    The variables are removed rather than asserted absent, because a developer's shell may well have
    them set; `monkeypatch` puts the shell back afterwards.
    """
    for name in REQUIRED:
        monkeypatch.delenv(name, raising=False)
    application = create_app(Settings(environment="test"), url="sqlite:///:memory:")
    with TestClient(application) as client:
        yield client
    application.state.session_factory.kw["bind"].dispose()


def test_the_capability_route_is_mounted_where_the_dialog_asks(unconfigured: TestClient) -> None:
    """`/api/feedback` is the tool's own prefix, not a `/v1` path, and it never names a value."""
    response = unconfigured.get("/api/feedback")

    assert response.status_code == 200
    body = response.json()
    assert body["enabled"] is False
    assert body["missing"] == list(REQUIRED)


def test_a_report_is_refused_until_the_tracker_is_configured(unconfigured: TestClient) -> None:
    """No credentials is a `503` naming the code, never a half-written issue."""
    response = unconfigured.post(
        "/api/feedback",
        json={"type": "bug", "subject": "A subject", "comments": "What happened."},
    )

    assert response.status_code == 503
    assert response.json()["detail"] == {"code": "feedback_unavailable"}
