"""The endpoint: what it answers, what it refuses, and what reaches the tracker."""

import json

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from feedback.api import config, jira
from feedback.api.router import build_router

ENV = {
    "JIRA_BASE_URL": "https://example.atlassian.net",
    "JIRA_EMAIL": "bot@example.com",
    "JIRA_API_TOKEN": "not-a-real-token",
    "JIRA_FEEDBACK_PROJECT": "DEMO",
    "FEEDBACK_LABELS": "in-app,feedback",
    "FEEDBACK_MAX_PER_HOUR": "2",
    "FEEDBACK_GLOBAL_MAX_PER_HOUR": "100",
}


@pytest.fixture
def client(monkeypatch):
    for name, value in ENV.items():
        monkeypatch.setenv(name, value)
    app = FastAPI()
    app.include_router(build_router())
    return TestClient(app)


@pytest.fixture
def filed(monkeypatch):
    """Record what the tracker would have been asked to do."""
    calls = {"issues": [], "attachments": [], "notes": []}

    async def create(subject, description, feedback_type, settings=None):
        calls["issues"].append({"subject": subject, "description": description, "type": feedback_type})
        return {"issue_key": "DEMO-1", "issue_url": "https://example.atlassian.net/browse/DEMO-1"}

    async def attach(issue_key, files, settings=None):
        calls["attachments"].append([item.name for item in files])

    async def note(issue_key, description, text, settings=None):
        calls["notes"].append(text)

    monkeypatch.setattr(jira, "create_feedback_issue", create)
    monkeypatch.setattr(jira, "attach_files", attach)
    monkeypatch.setattr(jira, "append_description_note", note)
    return calls


PAYLOAD = {
    "type": "bug",
    "subject": "  The <b>wind</b> arrows stop  ",
    "comments": "They freeze after a zoom.",
    "contact_email": "sailor@example.com",
    "app_version": "0.0.0-abc1234",
    "timezone": "Europe/London",
    "user_agent": "Mozilla/5.0",
    "viewport": "390x844 @2",
    "extra": {"map_zoom": 11},
}


def test_capability_reports_the_missing_variables(monkeypatch):
    for name in ENV:
        monkeypatch.delenv(name, raising=False)
    app = FastAPI()
    app.include_router(build_router())
    body = TestClient(app).get("/api/feedback").json()
    assert body["enabled"] is False
    assert body["missing"] == ["JIRA_BASE_URL", "JIRA_EMAIL", "JIRA_API_TOKEN", "JIRA_FEEDBACK_PROJECT"]


def test_capability_is_enabled_with_every_variable(client):
    assert client.get("/api/feedback").json() == {"enabled": True, "missing": []}


def test_submitting_files_one_issue_and_answers_201(client, filed):
    response = client.post("/api/feedback", json=PAYLOAD)
    assert response.status_code == 201
    assert response.json() == {
        "issue_key": "DEMO-1",
        "issue_url": "https://example.atlassian.net/browse/DEMO-1",
    }
    assert filed["issues"] == [
        {
            "subject": "The wind arrows stop",
            "type": "bug",
            "description": (
                "They freeze after a zoom.\n\nType: bug\n\nContact: sailor@example.com\n\n"
                "App version: 0.0.0-abc1234\nTimezone: Europe/London\nUser agent: Mozilla/5.0\n"
                "Viewport: 390x844 @2\nmap_zoom: 11"
            ),
        }
    ]


def test_an_existing_app_can_send_its_own_fields(client, filed):
    payload = dict(PAYLOAD, extra={"course_id": 7, "note": "<i>leg 2</i>"})
    client.post("/api/feedback", json=payload)
    assert "course_id: 7" in filed["issues"][0]["description"]
    assert "note: leg 2" in filed["issues"][0]["description"]


def test_a_configured_system_field_carries_its_option_id(monkeypatch):
    monkeypatch.setenv("FEEDBACK_SYSTEM_FIELD", "customfield_10037")
    monkeypatch.setenv("FEEDBACK_SYSTEM_VALUE", "10070")
    fields = jira._payload("subject", "description", "Bug", config.load())["fields"]
    assert fields["customfield_10037"] == {"id": "10070"}


@pytest.mark.parametrize("pair", [("", ""), ("customfield_10037", ""), ("", "10070")])
def test_the_system_field_needs_both_halves(monkeypatch, pair):
    monkeypatch.setenv("FEEDBACK_SYSTEM_FIELD", pair[0])
    monkeypatch.setenv("FEEDBACK_SYSTEM_VALUE", pair[1])
    fields = jira._payload("subject", "description", "Bug", config.load())["fields"]
    assert set(fields) == {"project", "summary", "description", "issuetype"}


def test_an_option_the_tracker_rejects_is_a_502(client, monkeypatch):
    monkeypatch.setenv("FEEDBACK_SYSTEM_FIELD", "customfield_10037")
    monkeypatch.setenv("FEEDBACK_SYSTEM_VALUE", "99999")

    async def rejected(settings, subject, description, issue_type):
        return httpx.Response(400, json={"errors": {"customfield_10037": "Option id '99999' is not valid"}})

    monkeypatch.setattr(jira, "_post", rejected)
    response = client.post("/api/feedback", json=PAYLOAD)
    assert response.status_code == 502
    assert response.json()["detail"] == {"code": "feedback_failed"}


def test_extra_must_be_an_object_of_simple_fields(client):
    for extra in ("not json", "[1, 2]", {("A" * 40): "x"}, {"Bad Key": "x"}, {"ok": {"nested": 1}}):
        response = client.post("/api/feedback", json=dict(PAYLOAD, extra=extra))
        assert response.status_code == 422


def test_a_missing_variable_answers_503(monkeypatch):
    app = FastAPI()
    app.include_router(build_router())
    for name in ENV:
        monkeypatch.delenv(name, raising=False)
    response = TestClient(app).post("/api/feedback", json=PAYLOAD)
    assert response.status_code == 503
    assert response.json()["detail"] == {"code": "feedback_unavailable"}


def test_the_subject_cap_is_100_characters(client, filed):
    accepted = client.post("/api/feedback", json=dict(PAYLOAD, subject="s" * 100))
    assert accepted.status_code == 201
    assert filed["issues"][0]["subject"] == "s" * 100
    refused = client.post("/api/feedback", json=dict(PAYLOAD, subject="s" * 101))
    assert refused.status_code == 422
    assert "100" in refused.json()["detail"][0]["msg"]


def test_a_bad_field_answers_422_without_echoing_the_text(client):
    response = client.post("/api/feedback", json=dict(PAYLOAD, contact_email="not-an-email"))
    assert response.status_code == 422
    body = response.json()
    assert body["detail"][0]["loc"] == ["contact_email"]
    assert "not-an-email" not in response.text


def test_the_per_ip_cap_answers_429_with_retry_after(client, filed):
    assert client.post("/api/feedback", json=PAYLOAD).status_code == 201
    assert client.post("/api/feedback", json=PAYLOAD).status_code == 201
    third = client.post("/api/feedback", json=PAYLOAD)
    assert third.status_code == 429
    assert int(third.headers["Retry-After"]) >= 1
    assert len(filed["issues"]) == 2


def test_an_unknown_content_type_answers_415(client):
    response = client.post("/api/feedback", content=b"x", headers={"content-type": "text/csv"})
    assert response.status_code == 415


def test_a_tracker_failure_answers_502(client, monkeypatch):
    async def boom(*args, **kwargs):
        raise jira.JiraError("no")

    monkeypatch.setattr(jira, "create_feedback_issue", boom)
    response = client.post("/api/feedback", json=PAYLOAD)
    assert response.status_code == 502
    assert response.json()["detail"] == {"code": "feedback_failed"}


PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32


def test_a_png_is_attached_by_its_bytes(client, filed):
    files = {"files": ("downloads/evil.txt", PNG, "text/plain")}
    fields = {key: str(value) for key, value in PAYLOAD.items() if key != "extra"}
    fields["extra"] = json.dumps(PAYLOAD["extra"])
    response = client.post("/api/feedback", data=fields, files=files)
    assert response.status_code == 201
    assert response.json() == {"issue_key": "DEMO-1", "issue_url": "https://example.atlassian.net/browse/DEMO-1"}
    assert filed["attachments"] == [["evil.png"]]


def test_an_upload_that_cannot_be_attached_is_noted_not_refiled(client, filed, monkeypatch):
    async def boom(*args, **kwargs):
        raise jira.JiraError("no")

    monkeypatch.setattr(jira, "attach_files", boom)
    files = {"files": ("shot.png", PNG, "image/png")}
    fields = {key: str(value) for key, value in PAYLOAD.items() if key != "extra"}
    response = client.post("/api/feedback", data=fields, files=files)
    assert response.status_code == 201
    assert response.json()["attachments_failed"] is True
    assert filed["notes"] and "shot.png" in filed["notes"][0]


def test_a_file_that_is_not_an_allowed_type_answers_415(client):
    files = {"files": ("run.svg", b"<svg xmlns='http://www.w3.org/2000/svg'></svg>", "image/svg+xml")}
    fields = {"type": "bug", "subject": "s", "comments": "c"}
    response = client.post("/api/feedback", data=fields, files=files)
    assert response.status_code == 415
    assert response.json()["detail"]["code"] == "feedback_attachment_type"


def test_settings_are_read_per_request(monkeypatch):
    app = FastAPI()
    app.include_router(build_router())
    client = TestClient(app)
    for name in ENV:
        monkeypatch.delenv(name, raising=False)
    assert client.get("/api/feedback").json()["enabled"] is False
    monkeypatch.setenv("JIRA_BASE_URL", "https://example.atlassian.net")
    monkeypatch.setenv("JIRA_EMAIL", "bot@example.com")
    monkeypatch.setenv("JIRA_API_TOKEN", "t")
    monkeypatch.setenv("JIRA_FEEDBACK_PROJECT", "DEMO")
    assert client.get("/api/feedback").json()["enabled"] is True


def test_a_malformed_number_names_the_variable(monkeypatch):
    monkeypatch.setenv("FEEDBACK_MAX_FILES", "three")
    with pytest.raises(config.ConfigError, match="FEEDBACK_MAX_FILES"):
        config.load()
