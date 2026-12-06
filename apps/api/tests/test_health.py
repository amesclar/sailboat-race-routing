"""The health endpoint the container and the crew's supervisor both rely on."""

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.version import read_version


def test_health_reports_ok() -> None:
    """A healthy process answers 200 with its environment and version."""
    settings = Settings(environment="test")
    client = TestClient(create_app(settings))
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "service": "api",
        "environment": "test",
        "version": settings.version,
    }


def test_health_reports_the_build_stamp() -> None:
    """The version names the product release and the commit, not a hand-maintained string."""
    client = TestClient(create_app(Settings(environment="test")))
    reported = client.get("/health").json()["version"]
    assert reported.startswith(f"{read_version()}-")
    assert reported.split("-")[1]


def test_health_defaults_to_development() -> None:
    """With no environment set, the service says so rather than guessing production."""
    client = TestClient(create_app())
    assert client.get("/health").json()["environment"] == "development"
