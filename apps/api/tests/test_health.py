"""The health endpoint the container and the crew's supervisor both rely on."""

from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from app import version
from app.config import Settings
from app.main import create_app
from app.version import read_version
from app.weather_usage import UpstreamUsage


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
        "google_satellite_enabled": False,
        "conditions": "live",
        "upstream_spend_today": 0.0,
        "data_sources": {
            "conditions_recordings": "not set",
            "constraints": "not set",
            "land_mask": "ready",
            "chart": "ready",
            "depth": "ready",
            "extraction": "not configured",
        },
        "missing": [],
    }


def test_health_names_the_code_the_process_is_serving(monkeypatch: pytest.MonkeyPatch) -> None:
    """A dev server that outlives a merge must not keep reporting the commit it started on."""
    stamps = iter(["0.0.0-aaaaaaa", "0.0.0-bbbbbbb"])
    monkeypatch.setattr(version, "build_stamp", lambda: next(stamps))
    client = TestClient(create_app(Settings(environment="test")))

    assert client.get("/health").json()["version"] == "0.0.0-aaaaaaa"
    assert client.get("/health").json()["version"] == "0.0.0-bbbbbbb"


def test_health_says_which_conditions_source_is_configured() -> None:
    """A recording and the network are different deployments, and a cold start should say which."""
    recorded = Settings(environment="test", conditions_recordings="/fixtures/weather")
    assert TestClient(create_app(recorded)).get("/health").json()["conditions"] == "recorded"
    assert (
        TestClient(create_app(Settings(environment="test"))).get("/health").json()["conditions"]
        == "live"
    )


def test_health_reports_todays_upstream_spend(tmp_path: Path) -> None:
    """The day's sum is the provider's own charge, not a recomputed weight."""
    path = tmp_path / "weather_cache.db"
    usage = UpstreamUsage(path)
    usage.record(
        httpx.Response(
            200,
            headers={"x-ratelimit-cost": "4"},
            request=httpx.Request("GET", "https://api.open-meteo.com/v1/forecast"),
        )
    )
    settings = Settings(environment="test", conditions_cache_path=str(path))
    body = TestClient(create_app(settings, url="sqlite:///:memory:")).get("/health").json()

    assert body["upstream_spend_today"] == 4.0


def test_a_file_database_turns_the_conditions_cache_on(tmp_path: Path) -> None:
    """A SQLite file has a volume to keep the cache on; the file is created on startup."""
    client = TestClient(
        create_app(Settings(environment="test"), url=f"sqlite:///{tmp_path}/app.db")
    )

    assert (tmp_path / "weather_cache.db").exists()
    assert client.get("/health").json()["upstream_spend_today"] == 0.0


def test_a_recording_can_also_be_cached_offline(tmp_path: Path) -> None:
    """The cache sits in front of whichever source answers, recording included."""
    settings = Settings(
        environment="test",
        conditions_recordings="/fixtures/weather",
        conditions_cache_path=str(tmp_path / "cache.db"),
    )
    client = TestClient(create_app(settings, url="sqlite:///:memory:"))

    assert client.get("/health").json()["conditions"] == "recorded"
    assert (tmp_path / "cache.db").exists()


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


def test_health_is_a_503_naming_a_setting_that_points_nowhere(tmp_path: Path) -> None:
    """A directory named in a setting and missing on disk would refuse every plan."""
    settings = Settings(
        environment="test",
        conditions_recordings=str(tmp_path / "gone"),
        constraints_path=str(tmp_path / "gone.json"),
        chart_dir=str(tmp_path / "no-charts"),
    )
    client = TestClient(create_app(settings, url="sqlite:///:memory:"))

    response = client.get("/health")

    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "degraded"
    assert body["missing"] == ["CONDITIONS_RECORDINGS", "CONSTRAINTS_PATH", "CHART_DIR"]
    assert body["data_sources"]["conditions_recordings"] == "set"


def test_health_names_a_land_grid_that_cannot_be_read(tmp_path: Path) -> None:
    """The grid ships with the image, so a missing one is reported and the API still serves."""
    settings = Settings(environment="test", land_mask_path=str(tmp_path / "gone.bin.z"))
    body = TestClient(create_app(settings)).get("/health").json()

    assert body["data_sources"]["land_mask"] == "missing"
    assert body["missing"] == []


def test_health_names_a_depth_grid_that_cannot_be_read(tmp_path: Path) -> None:
    """The depth grid ships with the image; a missing one makes routes say depth was not checked."""
    settings = Settings(environment="test", depth_mask_path=str(tmp_path / "gone.bin.z"))
    response = TestClient(create_app(settings)).get("/health")

    assert response.status_code == 503
    assert response.json()["data_sources"]["depth"] == "missing"
    assert response.json()["missing"] == ["DEPTH_MASK_PATH"]


def test_health_names_a_chart_recording_that_cannot_be_read(tmp_path: Path) -> None:
    """An empty directory is not a fault, but it is not chart data either, and the body says so."""
    settings = Settings(environment="test", chart_dir=str(tmp_path))
    response = TestClient(create_app(settings)).get("/health")

    assert response.status_code == 200
    assert response.json()["data_sources"]["chart"] == "missing"


def test_health_needs_all_three_provider_settings() -> None:
    """A key without a model is not a working path, and the body does not claim one."""
    client = TestClient(create_app(Settings(environment="test", extraction_api_key="secret-key")))
    assert client.get("/health").json()["extraction"] == "not configured"
