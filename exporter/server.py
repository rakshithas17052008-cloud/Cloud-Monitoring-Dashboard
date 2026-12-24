"""HTTP server exposing Prometheus metrics, health checks, and alert webhook receiver."""

from __future__ import annotations

from collections import deque
from datetime import datetime, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import logging
import signal
import sys
import threading
import time
from typing import Any, Optional

from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from exporter.config import ExporterConfig
from exporter.metrics_collector import SystemMetricsCollector

logger = logging.getLogger(__name__)


class ExporterHTTPServer(ThreadingHTTPServer):
    """Threading HTTP server carrying references to exporter state."""

    allow_reuse_address = True
    daemon_threads = True

    def __init__(
        self,
        server_address: tuple[str, int],
        config: ExporterConfig,
        collector: SystemMetricsCollector,
    ) -> None:
        self.config = config
        self.collector = collector
        self.start_time = time.time()
        self.alert_history: deque[dict[str, Any]] = deque(maxlen=config.max_alert_history)
        self.alert_lock = threading.Lock()
        super().__init__(server_address, ExporterRequestHandler)


class ExporterRequestHandler(BaseHTTPRequestHandler):
    """Request handler for /metrics, /health, /alerts, and /alerts/webhook."""

    server: ExporterHTTPServer

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        logger.debug("%s - %s", self.address_string(), format % args)

    def _send_json(self, status: HTTPStatus, payload: dict[str, Any]) -> None:
        body = json.dumps(payload, indent=2).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802
        path = self.path.split("?", 1)[0]

        if path == "/metrics":
            payload = generate_latest(self.server.collector.registry)
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", CONTENT_TYPE_LATEST)
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
            return

        if path == "/health":
            self._send_json(
                HTTPStatus.OK,
                {
                    "status": "ok",
                    "service": "cloud-monitoring-python-exporter",
                    "uptime_seconds": round(time.time() - self.server.start_time, 2),
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                },
            )
            return

        if path == "/alerts":
            with self.server.alert_lock:
                items = list(self.server.alert_history)
            self._send_json(
                HTTPStatus.OK,
                {"count": len(items), "alerts": items},
            )
            return

        if path == "/":
            html = (
                "<!doctype html><html><head><title>Cloud Monitoring Exporter</title></head>"
                "<body style='font-family:sans-serif;max-width:640px;margin:2rem auto;'>"
                "<h1>Cloud Monitoring Dashboard — Python Exporter</h1>"
                "<ul>"
                "<li><a href='/metrics'>/metrics</a> — Prometheus exposition format</li>"
                "<li><a href='/health'>/health</a> — JSON service health check</li>"
                "<li><a href='/alerts'>/alerts</a> — Recent Alertmanager webhooks</li>"
                "</ul>"
                "<p>POST Alertmanager webhook notifications to <code>/alerts/webhook</code>.</p>"
                "</body></html>"
            ).encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(html)))
            self.end_headers()
            self.wfile.write(html)
            return

        self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Unknown path: {path}"})

    def do_POST(self) -> None:  # noqa: N802
        path = self.path.split("?", 1)[0]
        if path != "/alerts/webhook":
            self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Unknown path: {path}"})
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length) if length > 0 else b"{}"
            payload = json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError) as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": f"Invalid JSON payload: {exc}"})
            return

        alerts = payload.get("alerts", []) if isinstance(payload, dict) else []
        if not isinstance(alerts, list):
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": "'alerts' field must be a list"})
            return

        received_at = datetime.now(timezone.utc).isoformat()
        with self.server.alert_lock:
            for alert in alerts:
                if not isinstance(alert, dict):
                    continue
                labels = alert.get("labels", {}) or {}
                severity = str(labels.get("severity", "unknown"))
                alertname = str(labels.get("alertname", "unknown"))
                self.server.collector.record_alert(severity=severity, alertname=alertname)
                entry = {
                    "received_at": received_at,
                    "status": alert.get("status", payload.get("status", "unknown")),
                    "alertname": alertname,
                    "severity": severity,
                    "instance": labels.get("instance", ""),
                    "summary": (alert.get("annotations", {}) or {}).get("summary", ""),
                }
                self.server.alert_history.appendleft(entry)
                logger.info(
                    "Alert webhook received: [%s] %s (%s) - %s",
                    entry["status"],
                    alertname,
                    severity,
                    entry["summary"],
                )

        self._send_json(
            HTTPStatus.OK,
            {"status": "received", "processed": len(alerts), "received_at": received_at},
        )


class BackgroundCollector(threading.Thread):
    """Periodically triggers system metric collection on a daemon thread."""

    def __init__(self, collector: SystemMetricsCollector, interval_seconds: int) -> None:
        super().__init__(daemon=True, name="metrics-collector")
        self.collector = collector
        self.interval_seconds = interval_seconds
        self._stop_event = threading.Event()

    def stop(self) -> None:
        self._stop_event.set()

    def run(self) -> None:
        while not self._stop_event.is_set():
            self.collector.collect()
            self._stop_event.wait(self.interval_seconds)


def configure_logging(level: str) -> None:
    logging.basicConfig(
        level=getattr(logging, level, logging.INFO),
        format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    )


def create_server(
    config: Optional[ExporterConfig] = None,
    collector: Optional[SystemMetricsCollector] = None,
) -> tuple[ExporterHTTPServer, BackgroundCollector]:
    cfg = config or ExporterConfig.from_env()
    col = collector or SystemMetricsCollector()
    col.collect()
    server = ExporterHTTPServer((cfg.host, cfg.port), cfg, col)
    bg = BackgroundCollector(col, cfg.scrape_interval)
    return server, bg


def main() -> int:
    config = ExporterConfig.from_env()
    configure_logging(config.log_level)

    server, bg = create_server(config=config)
    bg.start()

    def _handle_signal(signum: int, _frame: Any) -> None:
        logger.info("Received signal %s, shutting down exporter...", signum)
        bg.stop()
        threading.Thread(target=server.shutdown, daemon=True).start()

    signal.signal(signal.SIGINT, _handle_signal)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, _handle_signal)

    logger.info(
        "Python metrics exporter listening on http://%s:%d (interval=%ds)",
        config.host,
        config.port,
        config.scrape_interval,
    )
    try:
        server.serve_forever()
    finally:
        bg.stop()
        server.server_close()
        logger.info("Exporter stopped cleanly.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
