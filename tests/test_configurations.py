"""Validation tests for Prometheus, Alertmanager, Grafana, and Docker Compose configs."""

import json
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent


def _load_yaml(rel_path: str) -> dict:
    path = ROOT / rel_path
    assert path.exists(), f"Missing config file: {rel_path}"
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert isinstance(data, dict), f"Expected mapping in {rel_path}"
    return data


def test_prometheus_configs_valid() -> None:
    docker_cfg = _load_yaml("prometheus/prometheus.yml")
    job_names = {j["job_name"] for j in docker_cfg["scrape_configs"]}
    assert {"prometheus", "python_exporter", "node_exporter", "alertmanager"}.issubset(job_names)
    assert docker_cfg["global"]["scrape_interval"] == "15s"

    win_cfg = _load_yaml("prometheus/prometheus.windows.yml")
    win_jobs = {j["job_name"] for j in win_cfg["scrape_configs"]}
    assert {"prometheus", "python_exporter", "alertmanager"}.issubset(win_jobs)


def test_alert_rules_valid() -> None:
    rules_doc = _load_yaml("prometheus/rules/alert_rules.yml")
    assert "groups" in rules_doc and len(rules_doc["groups"]) >= 2

    alert_names = set()
    for group in rules_doc["groups"]:
        for rule in group["rules"]:
            assert "alert" in rule and "expr" in rule and "labels" in rule and "annotations" in rule
            assert rule["labels"]["severity"] in {"warning", "critical"}
            alert_names.add(rule["alert"])

    assert {
        "TargetDown",
        "PythonExporterUnhealthy",
        "HighCPUUsageWarning",
        "HighMemoryUsageWarning",
        "LowDiskSpaceWarning",
    }.issubset(alert_names)


def test_alertmanager_config_valid() -> None:
    for rel in ("alertmanager/alertmanager.yml", "alertmanager/alertmanager.windows.yml"):
        am = _load_yaml(rel)
        assert "route" in am and "receivers" in am and "inhibit_rules" in am
        receiver_names = {r["name"] for r in am["receivers"]}
        assert am["route"]["receiver"] in receiver_names

    win_am = _load_yaml("alertmanager/alertmanager.windows.yml")
    urls = [cfg["url"] for r in win_am["receivers"] for cfg in r.get("webhook_configs", [])]
    assert all("127.0.0.1:8000" in u for u in urls)


def test_grafana_provisioning_and_dashboard_valid() -> None:
    ds = _load_yaml("grafana/provisioning/datasources/prometheus.yml")
    assert ds["datasources"][0]["type"] == "prometheus"
    assert ds["datasources"][0]["uid"] == "prometheus-main"

    win_ds = _load_yaml("grafana/windows/provisioning/datasources/prometheus.yml")
    assert win_ds["datasources"][0]["url"] == "http://127.0.0.1:9090"
    assert win_ds["datasources"][0]["uid"] == "prometheus-main"

    prov = _load_yaml("grafana/provisioning/dashboards/dashboards.yml")
    assert prov["providers"][0]["options"]["path"] == "/var/lib/grafana/dashboards"

    win_prov = _load_yaml("grafana/windows/provisioning/dashboards/dashboards.yml")
    assert win_prov["providers"][0]["options"]["path"] == "${DASHBOARDS_PATH}"

    dashboard = json.loads((ROOT / "grafana/dashboards/system_overview.json").read_text(encoding="utf-8"))
    assert dashboard["uid"] == "cloud-monitoring-overview"
    assert len(dashboard["panels"]) >= 12
    for panel in dashboard["panels"]:
        assert panel["datasource"]["uid"] == "prometheus-main"
        assert panel["targets"]


def test_docker_compose_valid() -> None:
    compose = _load_yaml("docker-compose.yml")
    services = set(compose["services"].keys())
    assert {"python-exporter", "node-exporter", "prometheus", "alertmanager", "grafana"}.issubset(services)
    assert "monitoring_net" in compose["networks"]
    assert {"prometheus_data", "alertmanager_data", "grafana_data"}.issubset(set(compose["volumes"].keys()))
    # Verify internal services bind to localhost only for security
    for svc_name, svc in compose["services"].items():
        for mapping in svc.get("ports", []):
            assert mapping.startswith("127.0.0.1:"), f"{svc_name} port {mapping!r} must bind to 127.0.0.1"
