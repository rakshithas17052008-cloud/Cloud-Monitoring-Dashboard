"""Configuration management for the custom Python metrics exporter."""

from dataclasses import dataclass
import os
from dotenv import load_dotenv

load_dotenv()


def _parse_int(name: str, default: int, minimum: int = 1, maximum: int = 65535) -> int:
    raw = os.getenv(name, str(default)).strip()
    try:
        value = int(raw)
    except ValueError as exc:
        raise ValueError(f"Environment variable {name} must be an integer, got {raw!r}") from exc
    if not (minimum <= value <= maximum):
        raise ValueError(
            f"Environment variable {name} must be between {minimum} and {maximum}, got {value}"
        )
    return value


@dataclass(frozen=True)
class ExporterConfig:
    """Validated runtime settings for the exporter."""

    host: str = "0.0.0.0"
    port: int = 8000
    scrape_interval: int = 5
    log_level: str = "INFO"
    environment: str = "local"
    max_alert_history: int = 100

    @classmethod
    def from_env(cls) -> "ExporterConfig":
        """Build configuration from environment variables with safe defaults."""
        host = os.getenv("EXPORTER_HOST", "0.0.0.0").strip() or "0.0.0.0"
        port = _parse_int("EXPORTER_PORT", 8000, minimum=1, maximum=65535)
        scrape_interval = _parse_int("EXPORTER_SCRAPE_INTERVAL", 5, minimum=1, maximum=3600)
        log_level = os.getenv("EXPORTER_LOG_LEVEL", "INFO").strip().upper() or "INFO"
        environment = os.getenv("APP_ENV", "local").strip() or "local"
        max_alert_history = _parse_int("MAX_ALERT_HISTORY", 100, minimum=10, maximum=10000)
        return cls(
            host=host,
            port=port,
            scrape_interval=scrape_interval,
            log_level=log_level,
            environment=environment,
            max_alert_history=max_alert_history,
        )
