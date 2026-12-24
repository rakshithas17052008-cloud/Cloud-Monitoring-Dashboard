# Final Technical Project Report — Cloud Monitoring Dashboard

## 1. Project Introduction
The **Cloud Monitoring Dashboard** is a self-hosted, open-source cloud and infrastructure observability platform designed to collect, store, query, visualize, and alert on real-time system performance metrics. It uses a completely vendor-neutral stack without AWS services.

## 2. Problem Statement
Modern cloud and on-premise servers experience transient CPU spikes, memory leaks, disk exhaustion, and unexpected service outages. Without centralized telemetry and automated alerting, administrators only discover performance degradation after users experience downtime. Commercial SaaS monitoring platforms also incur recurring costs and raise data-privacy concerns for student and small-team deployments.

## 3. Project Objectives
- Collect real-time CPU, RAM, disk, network, process, and uptime metrics from host machines.
- Store metrics reliably in a time-series database with configurable retention.
- Query and analyze metrics using PromQL.
- Visualize live and historical trends in an auto-provisioned Grafana dashboard.
- Detect high resource utilization and unavailable targets automatically via Alertmanager rules.
- Package the complete stack reproducibly using Docker and Docker Compose.
- Validate functionality with automated unit, integration, and configuration tests.

## 4. Existing System and Proposed System
- **Existing / Manual Approach:** Checking Task Manager, `top`, `df -h`, or logs manually on individual servers provides only point-in-time snapshots, no historical retention, and no proactive alerts.
- **Proposed System:** A continuous pull-based observability pipeline (**Exporters → Prometheus TSDB → Grafana Dashboards + Alertmanager**) with historical retention, standardized HTTP `/metrics` endpoints, automated alert routing, and containerized deployment.

## 5. System Architecture
See [architecture.md](architecture.md) for the Mermaid architecture diagram. Exporters expose metrics over HTTP; Prometheus scrapes targets on fixed intervals (`5s` for the custom Python exporter, `15s` for system services); Grafana queries Prometheus via PromQL; Alertmanager receives firing alerts, groups/deduplicates them, and delivers webhook notifications.

## 6. Complete Technology Stack
- **Python 3.11+**, `psutil`, `prometheus-client`, `python-dotenv`, `requests`, `PyYAML`
- **Prometheus** (TSDB & rule engine) & **PromQL**
- **Alertmanager** (alert routing & deduplication)
- **Grafana OSS** (interactive dashboards & provisioning)
- **Node Exporter** (Linux/Docker) & **Windows Exporter** (Windows 11 host)
- **Docker** & **Docker Compose**
- **pytest** & **pytest-cov**
- **Git & GitHub**

## 7. Explanation of Every Technology
- **Python & `psutil`:** Cross-platform library reading live OS metrics (CPU, memory, disk partitions/I/O, network counters, boot time, PIDs).
- **`prometheus-client`:** Official Prometheus instrumentation library providing `Gauge`, `Counter`, `Info`, isolated `CollectorRegistry`, and exposition formatting.
- **Prometheus:** Pull-based time-series monitoring server with built-in TSDB and alerting rule evaluator.
- **PromQL:** Functional query language used to calculate averages, utilization ratios, and counter rates (`rate()`, `increase()`).
- **Alertmanager:** Handles alert grouping, silencing, inhibition rules, repeat intervals, and delivery receivers.
- **Grafana:** Web-based visualization layer supporting auto-provisioned datasources and JSON dashboards.
- **Node / Windows Exporter:** OS-specific exporters providing kernel-level metrics that complement the custom Python exporter.
- **Docker & Docker Compose:** Isolates each service on a private bridge network (`monitoring_net`) with persistent named volumes.

## 8. System Workflow
1. Exporters collect host telemetry and serve `/metrics`.
2. Prometheus scrapes targets periodically and persists timestamped samples.
3. Grafana queries Prometheus and refreshes the 14-panel dashboard every 5 seconds.
4. Prometheus evaluates alert rules every 15 seconds; breached thresholds transition from `pending` to `firing`.
5. Alertmanager groups and dispatches alerts to the configured webhook receiver (`/alerts/webhook`).
6. The custom Python exporter records received alerts in memory (`/alerts`) and increments `alerts_received_total`.

## 9. Folder Structure
Structured into clean, single-responsibility directories: `exporter/`, `prometheus/rules/`, `alertmanager/`, `grafana/provisioning/`, `grafana/dashboards/`, `scripts/`, `tests/`, and `docs/`.

## 10. Implementation Details
- `exporter/config.py`: Dataclass-based configuration loader with strict integer range validation.
- `exporter/metrics_collector.py`: Thread-safe `SystemMetricsCollector` with Windows-safe partition filtering, counter delta tracking (handling OS counter resets), and self-monitoring metrics (`exporter_up`, `exporter_scrape_duration_seconds`, `exporter_scrape_errors_total`).
- `exporter/server.py`: Standard-library `ThreadingHTTPServer` serving `/`, `/health`, `/metrics`, `/alerts`, and `POST /alerts/webhook`, paired with a daemon `BackgroundCollector` thread and graceful signal handling.
- `prometheus/prometheus.yml` & `prometheus/prometheus.windows.yml`: Docker and native Windows scrape configs.
- `grafana/dashboards/system_overview.json`: 14-panel dashboard referencing datasource UID `prometheus-main`.
- `docker-compose.yml` & `Dockerfile`: 5-service containerized stack running the Python exporter as non-root `appuser`.

## 11. Features and Functionalities
- Real-time CPU (overall & per-core), RAM/swap, disk usage & I/O, network RX/TX & errors, uptime, and process count monitoring.
- Service availability tracking via `up` and `exporter_up`.
- Built-in Alertmanager webhook receiver and history API.
- Automated config validation (`scripts/validate_configs.py`) and alert simulator (`scripts/simulate_alert.py`).

## 12. Dashboard Explanation
The **Cloud Monitoring Dashboard - System Overview** contains 14 panels:
- **KPI Row:** CPU Gauge, RAM Gauge, Max Disk Gauge, System Uptime, Running Processes, Targets Healthy (%).
- **Compute & Memory:** Total & Per-Core CPU timeseries, Memory Usage (Used/Available/Swap GiB) timeseries.
- **Network & Disk:** Inbound/Outbound Network traffic (B/s), Disk Read/Write throughput (B/s), Disk Partition Usage bar gauge.
- **Reliability & Alerts:** Target Status (`up` mapped to UP/DOWN), Exporter Scrape Duration (ms), Alerts Received by severity/alertname.

## 13. Alerting Mechanism
`prometheus/rules/alert_rules.yml` defines 9 alert rules grouped into `service_availability` and `resource_utilization` (`TargetDown`, `PythonExporterUnhealthy`, `HighScrapeErrors`, Warning/Critical CPU, RAM, and Disk). `alertmanager/alertmanager.yml` groups by `alertname`, `severity`, and `category`, routes critical alerts faster (`group_wait: 5s`), and uses inhibition rules so a critical alert suppresses redundant warnings for the same instance/category.

## 14. Testing Methodology and Results

### Automated Tests (`pytest` + `pytest-cov`)
- `scripts/validate_configs.py`: `[OK] Validated 10 YAML files and 1 JSON files.`
- `promtool check config prometheus\prometheus.windows.yml`: **`SUCCESS`** (`9 rules found`)
- `amtool check-config alertmanager\alertmanager.windows.yml`: **`SUCCESS`** (`1 inhibit rules`, `2 receivers`)
- `pytest -v --cov=exporter`: **`19 passed`**, **`90%` total coverage** (`config.py` `100%`, `metrics_collector.py` `97%`, `server.py` `79%`).

### Live End-to-End Verification (Native Windows 11 — No Docker)
| Component | Version | Port | Live Status | Evidence |
| --- | --- | --- | --- | --- |
| Python Exporter | 3.11.9 (`psutil 7.2.2`) | `8000` | **VERIFIED LIVE** | `OK (200)`, Prometheus target `up`, live host CPU (`8.9%`), RAM (`45.9%`–`50%`), disk (`45.4%`), uptime, processes (`208`) |
| Windows Exporter | `v0.32.2` | `9182` | **VERIFIED LIVE** | `OK (200)`, Prometheus target `up` |
| Prometheus | `v3.17.0` | `9090` | **VERIFIED LIVE** | `OK (200)`, all 4 scrape targets `up`, 9 alert rules loaded |
| Alertmanager | `v0.35.1` | `9093` | **VERIFIED LIVE** | `OK (200)`, `LiveCriticalTest` firing webhook delivered to `http://127.0.0.1:8000/alerts/webhook` |
| Grafana Enterprise | `v13.4.0` | `3001` | **VERIFIED LIVE** | `OK (200)`, `"database":"ok"`, `prometheus-main` datasource health `OK`, proxied query returned `50%`, auto-provisioned **14 panels** loaded |

## 15. Deployment Procedure
The primary deployment method is **native Windows 11** using `scripts\start_monitoring.ps1`, `check_monitoring.ps1`, `restart_monitoring.ps1`, and `stop_monitoring.ps1` with persistent data under `data\`. An optional Linux/Docker Compose alternative (`docker-compose.yml`) is retained in the repository. See [deployment_and_security.md](deployment_and_security.md).

## 16. Security Considerations
- All native services bind strictly to `127.0.0.1` (fixed `EXPORTER_HOST=127.0.0.1` in `.env` after live binding audit).
- Optional Docker image runs as non-root `appuser`.
- Credentials externalized in `.env` (gitignored); Grafana signup disabled.
- Large installers (`*.msi`, `*.zip`, `exporter/*.exe`, `bin/`) excluded via `.gitignore`.
- Recommended firewall (`ufw`) and SSH tunneling/TLS reverse proxy for remote Linux VM access.

## 17. Limitations
- Grafana's Windows MSI installed an extra background `Grafana` Windows Service on port `3000`; this project isolates its auto-provisioned instance on `127.0.0.1:3001` via `.env`.
- Alertmanager webhook alert history is stored in an in-memory ring buffer inside the Python exporter and resets on exporter restart.
- Optional Docker Compose deployment was validated statically (`validate_configs.py`) rather than run live because Docker Desktop is intentionally not installed on this workstation.

## 18. Future Enhancements
- Add TLS termination via Nginx or Caddy reverse proxy.
- Integrate Slack/Discord/Email SMTP notifications in production.
- Add blackbox exporter for HTTP/ICMP uptime probing of external web apps.
- Persist received alert history to SQLite or PostgreSQL.
- Set up GitHub Actions CI to run `validate_configs.py` and `pytest` on every push.

## 19. Conclusion
The Cloud Monitoring Dashboard successfully demonstrates a production-inspired, open-source observability stack using Python, Prometheus, Grafana, Alertmanager, and Docker Compose without relying on proprietary cloud services. All core source code, configurations, dashboards, alerting rules, automated tests, and documentation are complete and ready for containerized execution once Docker Desktop is installed.

## 20. References
- Prometheus Documentation: https://prometheus.io/docs/
- Grafana Documentation: https://grafana.com/docs/
- Alertmanager Documentation: https://prometheus.io/docs/alerting/latest/alertmanager/
- psutil Documentation: https://psutil.readthedocs.io/
- prometheus-client (Python): https://github.com/prometheus/client_python
- Windows Exporter: https://github.com/prometheus-community/windows_exporter
