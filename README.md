# Cloud Monitoring Dashboard (Project 3)

A complete, open-source, self-hosted cloud and infrastructure monitoring platform built for **native Windows 11 deployment** (no Docker required) using **Python**, **Prometheus**, **Grafana**, **Alertmanager**, **Windows Exporter**, and **PowerShell** — with **zero AWS services**. *(Optional Docker Compose files are retained as an alternative for Linux/container deployments.)*

---

## Features

- **Custom Python Metrics Exporter (`:8000`)**: Collects CPU (total & per-core), RAM, swap, disk partitions, disk I/O, network throughput & errors, system uptime, running processes, and exporter self-health using `psutil` and `prometheus-client`.
- **Alert Webhook Receiver (`/alerts/webhook`)**: Built-in endpoint to receive, log, record (`alerts_received_total`), and inspect (`/alerts`) Alertmanager notifications.
- **Prometheus Integration (`:9090`)**: Separate Docker Compose (`prometheus/prometheus.yml`) and native Windows (`prometheus/prometheus.windows.yml`) configurations with persistent TSDB storage.
- **Grafana Auto-Provisioned Dashboard (`:3000`)**: Automatically connects to Prometheus and loads a 14-panel **System Overview** dashboard with gauges, time-series graphs, bar gauges, and `up` status indicators.
- **Alerting & Alertmanager (`:9093`)**: Rules covering `TargetDown`, `PythonExporterUnhealthy`, `HighScrapeErrors`, high CPU/RAM (warning & critical), and low disk space, with grouping, deduplication, and inhibition rules.
- **Security by Default**: All container ports bind strictly to `127.0.0.1` so internal monitoring endpoints are never exposed publicly by default.

---

## Technology Stack

| Layer | Technology | Role |
| --- | --- | --- |
| Custom Exporter | Python 3.11+, `psutil`, `prometheus-client` | Collects host metrics & exposes `/metrics`, `/health`, `/alerts/webhook` |
| OS Exporters | Node Exporter (Linux/Docker), Windows Exporter (Windows host) | Kernel & OS performance counters |
| Storage & Querying | Prometheus + PromQL | Scrapes targets, stores time-series data, evaluates alert rules |
| Alerting | Alertmanager | Groups, deduplicates, inhibits, and routes notifications |
| Visualization | Grafana OSS | Interactive dashboards & historical graphs |
| Containerization | Docker & Docker Compose | Reproducible multi-service orchestration with named volumes |
| Testing | `pytest`, `pytest-cov`, `requests`, `PyYAML` | Unit, integration, and configuration validation tests |
| Version Control | Git & GitHub | Source control & milestone tracking |

---

## Project Structure

```text
Cloud Monitoring Dashboard/
├── exporter/                # Custom Python exporter (config, collector, HTTP server)
├── prometheus/              # Docker & native Windows configs
│   └── rules/               # Alerting rules (alert_rules.yml)
├── alertmanager/            # Alertmanager routing & inhibition config
├── grafana/
│   ├── provisioning/        # Auto-provisioned datasource & dashboard loader
│   └── dashboards/          # System Overview dashboard JSON
├── scripts/                 # Config validator & alert webhook simulator
├── tests/                   # Automated pytest suite
├── docs/                    # Architecture, PromQL, deployment, report & interview Q&A
├── Dockerfile               # Non-root Python exporter image
├── docker-compose.yml       # Full 5-service stack with persistent volumes
├── .env.example             # Environment variable template
├── requirements.txt         # Python dependencies
└── README.md
```

---

## Quick Start (Native Windows 11 — No Docker)

```powershell
# 1. Start all installed services in order (Python exporter, Windows Exporter, Alertmanager, Prometheus, Grafana)
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\start_monitoring.ps1

# 2. Check status & HTTP health of all services
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\check_monitoring.ps1

# 3. Restart all services cleanly
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\restart_monitoring.ps1

# 4. Stop all services (preserves persistent data in data/)
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\stop_monitoring.ps1
```

Place extracted binaries inside `bin\` (gitignored) or install them to `C:\Program Files\`:
- `bin\prometheus\prometheus.exe`
- `bin\alertmanager\alertmanager.exe`
- `bin\grafana\bin\grafana-server.exe` (or `C:\Program Files\GrafanaLabs\grafana\bin\grafana-server.exe`)
- `bin\windows_exporter\windows_exporter.exe` (or MSI service on port `9182`)

Local endpoints (bound strictly to `127.0.0.1`):
- Grafana: http://127.0.0.1:3000 (credentials from `.env`)
- Prometheus: http://127.0.0.1:9090
- Alertmanager: http://127.0.0.1:9093
- Python Exporter: http://127.0.0.1:8000
- Windows Exporter: http://127.0.0.1:9182

Simulate a test Alertmanager webhook:

```powershell
.\.venv\Scripts\python.exe scripts\simulate_alert.py --status firing --alertname HighCPUUsageWarning --severity warning
```

### Optional Alternative: Docker Compose (Linux / Containers)

If you later deploy on a Linux VM or install Docker Desktop, you can alternatively run:

```powershell
Copy-Item .env.example .env
# Edit .env to set a strong GRAFANA_ADMIN_PASSWORD
docker compose up -d --build
```

---

## Testing & Validation

```powershell
# Validate all YAML and JSON configuration files
.\.venv\Scripts\python.exe scripts\validate_configs.py

# Run unit + integration + configuration tests with coverage
.\.venv\Scripts\pytest.exe -v --cov=exporter --cov-report=term-missing
```

---

## API & Metrics Endpoints

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/` | HTML status page with links |
| `GET` | `/health` | JSON health check (`status`, `uptime_seconds`, `timestamp`) |
| `GET` | `/metrics` | Prometheus text format metrics |
| `GET` | `/alerts` | JSON list of recent received Alertmanager webhooks |
| `POST` | `/alerts/webhook` | Accepts Alertmanager webhook JSON payloads |

See [promql_queries.md](docs/promql_queries.md) for ready-to-use PromQL queries covering every exported metric.

---

## Documentation

- [Architecture & Workflow](docs/architecture.md)
- [PromQL Query Reference](docs/promql_queries.md)
- [Deployment & Security Guide](docs/deployment_and_security.md)
- [Final Technical Project Report](docs/final_project_report.md)
- [Technical Interview Questions & Answers](docs/interview_qa.md)

---

## Troubleshooting

| Symptom | Cause | Fix |
| --- | --- | --- |
| `python` cannot find `psutil` | `.venv` not activated | Run `.\.venv\Scripts\Activate.ps1` or call `.\.venv\Scripts\python.exe` |
| Port `8000` already in use | Another process bound to 8000 | Set `EXPORTER_PORT=8001` in `.env` and update scrape target |
| Node Exporter not showing Windows host metrics | Linux Node Exporter runs inside Docker VM | Install **Windows Exporter** natively on port `9182` and uncomment its job in `prometheus.yml` |
| Grafana shows "No data" | Prometheus scrape failing or wrong UID | Check `http://127.0.0.1:9090/targets` and confirm datasource UID is `prometheus-main` |
| Alert webhook returns `400` | Invalid JSON or non-list `alerts` field | Verify payload matches Alertmanager webhook v4 JSON format |
