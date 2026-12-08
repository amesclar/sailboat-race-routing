"""The settings read from the environment: the extraction provider and its two caps."""

from __future__ import annotations

import pytest

from app.config import (
    DEFAULT_MAX_OUTPUT_TOKENS,
    DEFAULT_MAX_RUN_TOKENS,
    DEFAULT_MONTH_TOKENS,
    Settings,
    get_settings,
)


def test_the_provider_settings_come_from_the_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("EXTRACTION_API_KEY", "secret-key")
    monkeypatch.setenv("EXTRACTION_API_URL", "https://provider.test/v1/chat")
    monkeypatch.setenv("EXTRACTION_MODEL", "small-model")

    settings = get_settings()

    assert settings.extraction_api_key == "secret-key"
    assert settings.extraction_api_url == "https://provider.test/v1/chat"
    assert settings.extraction_model == "small-model"
    assert settings.extraction_configured is True


def test_an_empty_provider_setting_is_absent_rather_than_blank(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A compose file that passes an unset variable through leaves it empty, not configured."""
    monkeypatch.setenv("EXTRACTION_API_KEY", "")
    monkeypatch.setenv("EXTRACTION_API_URL", "")
    monkeypatch.setenv("EXTRACTION_MODEL", "")

    settings = get_settings()

    assert settings.extraction_api_key is None
    assert settings.extraction_configured is False


def test_the_chart_directory_defaults_to_the_bundled_extracts(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The image carries a recording, so a deployment with no setting still has a shoreline."""
    monkeypatch.delenv("CHART_DIR", raising=False)
    settings = get_settings()
    assert settings.chart_dir is None
    assert settings.chart_directory.endswith("app/data/chart")

    monkeypatch.setenv("CHART_DIR", "/srv/charts")
    named = get_settings()
    assert named.chart_directory == "/srv/charts"


def test_the_depth_grid_defaults_to_the_bundled_copy(monkeypatch: pytest.MonkeyPatch) -> None:
    """The image carries a depth grid, so a deployment with no setting still tests a draft."""
    monkeypatch.delenv("DEPTH_MASK_PATH", raising=False)
    settings = get_settings()
    assert settings.depth_mask_path is None
    assert settings.depth_mask_file.endswith("app/data/depth_1km_sf_bay.bin.z")

    monkeypatch.setenv("DEPTH_MASK_PATH", "/srv/depth.bin.z")
    named = get_settings()
    assert named.depth_mask_file == "/srv/depth.bin.z"


def test_the_caps_have_defaults_and_can_be_raised(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in (
        "EXTRACTION_MAX_RUN_TOKENS",
        "EXTRACTION_MONTH_TOKENS",
        "EXTRACTION_MAX_OUTPUT_TOKENS",
    ):
        monkeypatch.delenv(name, raising=False)
    defaults = get_settings()
    assert defaults.extraction_max_run_tokens == DEFAULT_MAX_RUN_TOKENS
    assert defaults.extraction_month_tokens == DEFAULT_MONTH_TOKENS
    assert defaults.extraction_max_output_tokens == DEFAULT_MAX_OUTPUT_TOKENS

    monkeypatch.setenv("EXTRACTION_MAX_RUN_TOKENS", "12000")
    monkeypatch.setenv("EXTRACTION_MONTH_TOKENS", "90000")
    monkeypatch.setenv("EXTRACTION_MAX_OUTPUT_TOKENS", "1500")
    raised = get_settings()
    assert raised.extraction_max_run_tokens == 12_000
    assert raised.extraction_month_tokens == 90_000
    assert raised.extraction_max_output_tokens == 1_500


def test_a_cap_that_is_not_a_number_is_refused_by_name(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("EXTRACTION_MONTH_TOKENS", "lots")
    with pytest.raises(ValueError, match="EXTRACTION_MONTH_TOKENS"):
        get_settings()


def test_a_google_key_is_what_makes_the_satellite_row_drawable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The key is the only thing that can open a session (SCRUM-822)."""
    monkeypatch.delenv("GCP_MAP_KEY", raising=False)
    assert get_settings().google_satellite_enabled is False
    assert Settings(google_maps_key="k").google_satellite_enabled is True


def test_a_cap_of_zero_is_refused_rather_than_disabling_the_path(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("EXTRACTION_MAX_RUN_TOKENS", "0")
    with pytest.raises(ValueError, match="EXTRACTION_MAX_RUN_TOKENS"):
        get_settings()


def test_the_web_bundle_and_the_conditions_source_come_from_the_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """One container serving the page sets the bundle's directory; a recording is a source."""
    monkeypatch.setenv("WEB_DIST", "/app/web")
    monkeypatch.setenv("CONDITIONS_RECORDINGS", "/fixtures/weather")

    settings = get_settings()

    assert settings.web_dist == "/app/web"
    assert settings.conditions_source == "recorded"


def test_an_unset_web_bundle_and_conditions_source_are_absent_rather_than_blank(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("WEB_DIST", "")
    monkeypatch.delenv("CONDITIONS_RECORDINGS", raising=False)

    settings = get_settings()

    assert settings.web_dist is None
    assert settings.conditions_source == "live"
