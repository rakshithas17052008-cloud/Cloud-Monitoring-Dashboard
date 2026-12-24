"""Unit tests for exporter.config."""

import pytest

from exporter.config import ExporterConfig


def test_default_config(monkeypatch: pytest.MonkeyPatch) -> None:
    for var in (
        "EXPORTER_HOST",
        "EXPORTER_PORT",
        "EXPORTER_SCRAPE_INTERVAL",
        "EXPORTER_LOG_LEVEL",
        "APP_ENV",
        "MAX_ALERT_HISTORY",
    ):
        monkeypatch.delenv(var, raising=False)

    cfg = ExporterConfig.from_env()
    assert cfg.host == "0.0.0.0"
    assert cfg.port == 8000
    assert cfg.scrape_interval == 5
    assert cfg.log_level == "INFO"
    assert cfg.max_alert_history == 100


def test_custom_env_config(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("EXPORTER_HOST", "127.0.0.1")
    monkeypatch.setenv("EXPORTER_PORT", "9123")
    monkeypatch.setenv("EXPORTER_SCRAPE_INTERVAL", "10")
    monkeypatch.setenv("EXPORTER_LOG_LEVEL", "debug")

    cfg = ExporterConfig.from_env()
    assert cfg.host == "127.0.0.1"
    assert cfg.port == 9123
    assert cfg.scrape_interval == 10
    assert cfg.log_level == "DEBUG"


def test_invalid_port_raises_value_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("EXPORTER_PORT", "not_a_number")
    with pytest.raises(ValueError, match="EXPORTER_PORT"):
        ExporterConfig.from_env()


def test_out_of_range_port_raises_value_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("EXPORTER_PORT", "70000")
    with pytest.raises(ValueError, match="between 1 and 65535"):
        ExporterConfig.from_env()
