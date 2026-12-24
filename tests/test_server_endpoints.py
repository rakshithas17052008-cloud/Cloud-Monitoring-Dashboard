"""Integration tests for the exporter HTTP server endpoints."""

import threading
from typing import Generator

import pytest
import requests
from prometheus_client import CollectorRegistry

from exporter.config import ExporterConfig
from exporter.metrics_collector import SystemMetricsCollector
from exporter.server import BackgroundCollector, ExporterHTTPServer


@pytest.fixture()
def live_server() -> Generator[str, None, None]:
    cfg = ExporterConfig(host="127.0.0.1", port=0, scrape_interval=60, log_level="WARNING")
    collector = SystemMetricsCollector(registry=CollectorRegistry())
    collector.collect()
    server = ExporterHTTPServer(("127.0.0.1", 0), cfg, collector)
    bg = BackgroundCollector(collector, cfg.scrape_interval)
    port = server.server_address[1]

    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    bg.start()

    try:
        yield f"http://127.0.0.1:{port}"
    finally:
        bg.stop()
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)


def test_health_endpoint(live_server: str) -> None:
    resp = requests.get(f"{live_server}/health", timeout=5)
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["service"] == "cloud-monitoring-python-exporter"
    assert body["uptime_seconds"] >= 0


def test_metrics_endpoint(live_server: str) -> None:
    resp = requests.get(f"{live_server}/metrics", timeout=5)
    assert resp.status_code == 200
    assert "text/plain" in resp.headers["Content-Type"]
    text = resp.text
    assert "system_cpu_usage_percent" in text
    assert "system_memory_usage_percent" in text
    assert "exporter_up 1.0" in text


def test_root_endpoint_returns_html(live_server: str) -> None:
    resp = requests.get(f"{live_server}/", timeout=5)
    assert resp.status_code == 200
    assert "text/html" in resp.headers["Content-Type"]
    assert "/metrics" in resp.text


def test_alert_webhook_firing_and_resolved(live_server: str) -> None:
    firing_payload = {
        "status": "firing",
        "alerts": [
            {
                "status": "firing",
                "labels": {"alertname": "HighCPUUsageWarning", "severity": "warning", "instance": "localhost:8000"},
                "annotations": {"summary": "CPU above 80%"},
            }
        ],
    }
    post_resp = requests.post(f"{live_server}/alerts/webhook", json=firing_payload, timeout=5)
    assert post_resp.status_code == 200
    assert post_resp.json()["processed"] == 1

    alerts_resp = requests.get(f"{live_server}/alerts", timeout=5)
    assert alerts_resp.status_code == 200
    data = alerts_resp.json()
    assert data["count"] == 1
    assert data["alerts"][0]["alertname"] == "HighCPUUsageWarning"
    assert data["alerts"][0]["status"] == "firing"

    metrics_resp = requests.get(f"{live_server}/metrics", timeout=5)
    assert 'alerts_received_total{alertname="HighCPUUsageWarning",severity="warning"} 1.0' in metrics_resp.text


def test_alert_webhook_rejects_invalid_json(live_server: str) -> None:
    resp = requests.post(
        f"{live_server}/alerts/webhook",
        data=b"{not-json",
        headers={"Content-Type": "application/json"},
        timeout=5,
    )
    assert resp.status_code == 400


def test_unknown_route_returns_404(live_server: str) -> None:
    resp = requests.get(f"{live_server}/nonexistent", timeout=5)
    assert resp.status_code == 404
    assert requests.post(f"{live_server}/nonexistent", timeout=5).status_code == 404
