# Technical Interview Questions & Answers — Cloud Monitoring Dashboard

### Q1. Why does Prometheus use a pull-based model instead of push?
Prometheus periodically scrapes HTTP `/metrics` endpoints. Pulling makes target health detection trivial (a failed scrape sets `up == 0`), avoids overloading the monitoring server with push storms, and allows developers to inspect raw metrics directly in a browser.

### Q2. What is the difference between a Gauge and a Counter in Prometheus?
- A **Gauge** goes up and down (e.g., `system_cpu_usage_percent`, `system_memory_used_bytes`).
- A **Counter** only increases monotonically and resets on restart (e.g., `system_network_bytes_sent_total`, `alerts_received_total`). We apply `rate()` or `increase()` to counters in PromQL.

### Q3. Why did you handle counter resets in `SystemMetricsCollector._inc_delta`?
If an OS network/disk counter wraps or resets, `current < previous`. Subtracting would produce a negative delta, which raises a `ValueError` on Prometheus `Counter.inc()`. Checking `current >= previous` safely updates the baseline without crashing.

### Q4. Why can't Linux Node Exporter monitor a native Windows 11 host inside Docker Desktop?
Node Exporter reads Linux `/proc` and `/sys` filesystems. Inside Docker Desktop on Windows, it runs inside the WSL 2 Linux VM and only reports the VM's stats. Native Windows monitoring requires **Windows Exporter** (port `9182`) running directly on Windows.

### Q5. Why does `docker-compose.yml` bind ports to `127.0.0.1`?
Binding to `0.0.0.0` exposes Prometheus, Alertmanager, and exporters to the public network without built-in authentication. Binding to `127.0.0.1` restricts access to the host itself (or via SSH tunneling / a TLS reverse proxy).

### Q6. How do Alertmanager inhibition rules work in this project?
If a `critical` alert (e.g., `HighCPUUsageCritical`) is firing for an instance and category, Alertmanager automatically suppresses the corresponding `warning` alert (`HighCPUUsageWarning`) so operators aren't flooded with duplicate notifications.

### Q7. Why use a `BackgroundCollector` thread instead of running `psutil` inside every `GET /metrics` request?
Collecting disk/CPU/network stats on every HTTP request increases scrape latency and allows concurrent scrapes to contend on `psutil.cpu_percent()`. Running collection on a background daemon thread keeps `/metrics` fast and deterministic.

### Q8. How does Grafana auto-provision the dashboard on startup?
`grafana/provisioning/datasources/prometheus.yml` registers Prometheus with UID `prometheus-main`, and `grafana/provisioning/dashboards/dashboards.yml` instructs Grafana to load JSON dashboards from `/var/lib/grafana/dashboards` automatically without manual UI setup.

### Q9. What happens if Prometheus or Grafana restarts in Docker?
Named volumes (`cmd_prometheus_data`, `cmd_grafana_data`, `cmd_alertmanager_data`) persist TSDB blocks, dashboards, and silences outside container layers, so restarting or recreating containers preserves historical data.

### Q10. How did you verify the exporter without waiting for Prometheus to be installed?
By writing isolated unit tests using a fresh `CollectorRegistry`, integration tests spinning up the real HTTP server on an ephemeral port (`port=0`), a YAML/JSON validator script (`scripts/validate_configs.py`), and a webhook simulator (`scripts/simulate_alert.py`).
