"""The health endpoint the container and the crew's supervisor both rely on."""

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def test_health_reports_ok() -> None:
    """A healthy process answers 200 with its environment and version."""
    client = TestClient(create_app(Settings(environment="test")))
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "service": "api",
        "environment": "test",
        "version": "0.1.0",
    }


def test_health_defaults_to_development() -> None:
    """With no environment set, the service says so rather than guessing production."""
    client = TestClient(create_app())
    assert client.get("/health").json()["environment"] == "development"
