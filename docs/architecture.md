# Architecture & Workflow — Cloud Monitoring Dashboard

## 1. Overview

The **Cloud Monitoring Dashboard** is an open-source, self-hosted observability platform built without any AWS services. It uses a **pull-based metrics collection architecture** powered by Prometheus, paired with a custom Python exporter, OS-level exporters (Node Exporter for Linux, Windows Exporter for Windows), Alertmanager for alert routing, and Grafana for interactive visualization.

## 2. System Architecture Diagram

```mermaid
flowchart LR
    subgraph Targets["Monitored Host / Containers"]
        PY["Custom Python Exporter\n(:8000/metrics)\npsutil + prometheus_client"]
        NE["Node Exporter (Linux / Docker)\n(:9100/metrics)"]
        WE["Windows Exporter (Optional Native)\n(:9182/metrics)"]
    end

    subgraph Core["Observability Stack (Docker Network: monitoring_net)"]
        PROM["Prometheus Server\n(:9090)\nScraper + TSDB + Rule Engine"]
        AM["Alertmanager\n(:9093)\nGrouping, Deduplication & Routing"]
        GRAF["Grafana\n(:3000)\nDashboards & Visualization"]
    end

    subgraph Consumers["Operators & Notification Channels"]
        UI["Web Browser\nInteractive Dashboards"]
        NOTIF["Webhook / Email / Console\nAlert Notifications"]
    end

    PROM -- "HTTP Scrape (PromQL)\nevery 15s" --> PY
    PROM -- "HTTP Scrape\nevery 15s" --> NE
    PROM -- "HTTP Scrape\nevery 15s" --> WE
    PROM -- "Evaluates Rules &\nFires Alerts" --> AM
    AM -- "Dispatches Alerts" --> NOTIF
    GRAF -- "Queries via PromQL" --> PROM
    UI -- "Views Panels" --> GRAF
```

## 3. Component Responsibilities & Port Mapping

| Component | Technology | Default Port | Purpose |
| --- | --- | --- | --- |
| **Custom Python Exporter** | Python 3.11+, `psutil`, `prometheus-client` | `8000` | Collects host CPU, memory, disk, network, process, and service-health metrics and exposes `/metrics` and `/health`. |
| **Node Exporter** | Prometheus Node Exporter (Linux/Docker) | `9100` | Exposes detailed Linux kernel, CPU, filesystem, and network metrics (used in Docker and Linux VM deployments). |
| **Windows Exporter** | Prometheus Windows Exporter (optional) | `9182` | Exposes native Windows OS performance counters when running directly on Windows without Docker. |
| **Prometheus** | Prometheus Server | `9090` | Periodically scrapes `/metrics` endpoints, stores time-series data in TSDB, executes PromQL queries, and evaluates alert rules. |
| **Alertmanager** | Prometheus Alertmanager | `9093` | Receives firing/resolved alerts from Prometheus, handles deduplication/grouping/silencing, and routes notifications. |
| **Grafana** | Grafana OSS | `3000` | Connects to Prometheus as a data source and renders interactive dashboards for CPU, memory, disk, network, and uptime. |

## 4. End-to-End Project Workflow

1. **Metric Collection (Pull Model)**
   - The **Custom Python Exporter**, **Node Exporter**, and (optionally) **Windows Exporter** continuously expose live system metrics in Prometheus text exposition format over HTTP (`/metrics`).
2. **Scraping & Time-Series Storage**
   - **Prometheus** scrapes every configured target at the defined `scrape_interval` (e.g., 15 seconds) and appends timestamped metric samples into its local Time-Series Database (TSDB).
3. **Querying & Analysis**
   - Users and dashboards query stored metrics using **PromQL** (Prometheus Query Language) for rates, utilization percentages, moving averages, and target health (`up`).
4. **Visualization**
   - **Grafana** queries Prometheus via HTTP API and displays real-time and historical panels for CPU, memory, disk I/O and capacity, network throughput, and service availability.
5. **Alert Evaluation & Notification**
   - Prometheus evaluates rule files (e.g., `HighCPUUsage`, `HighMemoryUsage`, `TargetDown`) continuously. When thresholds are breached for the configured `for` duration, alerts are sent to **Alertmanager**.
   - Alertmanager groups, deduplicates, and routes notifications to configured receivers (e.g., local webhook receiver, email/SMTP, or Slack/Discord webhooks).
6. **Containerization & Persistence**
   - In Docker Compose deployments, all services run on an isolated bridge network (`monitoring_net`) with named volumes persisting Prometheus TSDB data and Grafana dashboards/settings across restarts.

## 5. Directory Structure

```text
Cloud Monitoring Dashboard/
├── exporter/                # Custom Python metrics exporter (Phase 2)
├── prometheus/              # Prometheus configuration (Phase 3)
│   └── rules/               # Alerting rules (Phase 5)
├── alertmanager/            # Alertmanager routing configuration (Phase 5)
├── grafana/                 # Grafana provisioning and dashboards (Phase 4)
│   ├── provisioning/
│   │   ├── datasources/
│   │   └── dashboards/
│   └── dashboards/
├── scripts/                 # Helper, validation, and alert-test scripts
├── tests/                   # Automated pytest test suite (Phase 7)
├── docs/                    # Architecture, guides, report, interview Q&A
├── .env.example             # Environment variable template
├── .gitignore               # Git ignore rules
└── requirements.txt         # Python dependencies
```

## 6. Deployment Note for This Workstation

This workstation runs **Windows 11 Home** with **Python 3.11.9** and **Git 2.52.0**, and uses a **native Windows deployment (no Docker required)** via PowerShell automation scripts:

- `scripts\start_monitoring.ps1` starts Python Exporter (`:8000`), Windows Exporter (`:9182`), Alertmanager (`:9093`), Prometheus (`:9090`), and Grafana (`:3001` in `.env` / `:3000` default) in dependency order.
- Persistent storage lives locally in `data\prometheus`, `data\alertmanager`, and `data\grafana`.
- Optional `Dockerfile` and `docker-compose.yml` are retained as an alternative for Linux cloud VM deployments.
