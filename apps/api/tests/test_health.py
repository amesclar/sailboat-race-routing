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
        "extraction": "not configured",
        "conditions": "live",
    }


def test_health_says_which_conditions_source_is_configured() -> None:
    """A recording and the network are different deployments, and a cold start should say which."""
    recorded = Settings(environment="test", conditions_recordings="/fixtures/weather")
    assert TestClient(create_app(recorded)).get("/health").json()["conditions"] == "recorded"
    assert (
        TestClient(create_app(Settings(environment="test"))).get("/health").json()["conditions"]
        == "live"
    )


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


def test_health_reports_whether_an_extraction_key_is_configured() -> None:
    """The health body says a key is set, and nothing about the key itself."""
    client = TestClient(
        create_app(
            Settings(
                environment="test",
                extraction_api_key="secret-key",
                extraction_api_url="https://provider.test/v1/chat",
                extraction_model="small-model",
            )
        )
    )
    body = client.get("/health").json()

    assert body["extraction"] == "configured"
    assert "secret-key" not in str(body)


def test_health_needs_all_three_provider_settings() -> None:
    """A key without a model is not a working path, and the body does not claim one."""
    client = TestClient(create_app(Settings(environment="test", extraction_api_key="secret-key")))
    assert client.get("/health").json()["extraction"] == "not configured"
