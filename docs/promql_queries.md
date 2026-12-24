# PromQL Query Reference — Cloud Monitoring Dashboard

All queries below match the metrics exposed by the custom Python exporter (`exporter/metrics_collector.py`).

## 1. Service Availability

```promql
# Up/down status for every scrape target (1 = up, 0 = down)
up

# Check specifically if the custom Python exporter is reachable
up{job="python_exporter"}

# Percentage of targets currently healthy
(sum(up) / count(up)) * 100

# System uptime in hours
system_uptime_seconds / 3600
```

## 2. CPU Metrics

```promql
# Current overall CPU utilization (%)
system_cpu_usage_percent

# Average CPU usage over the last 5 minutes
avg_over_time(system_cpu_usage_percent[5m])

# Per-core CPU usage (%)
system_cpu_core_usage_percent

# Peak CPU usage across the last hour
max_over_time(system_cpu_usage_percent[1h])
```

## 3. Memory Metrics

```promql
# Physical RAM utilization (%)
system_memory_usage_percent

# Used RAM in GiB
system_memory_used_bytes / (1024^3)

# Available RAM in GiB
system_memory_available_bytes / (1024^3)

# Swap / pagefile utilization (%)
system_swap_usage_percent
```

## 4. Disk Metrics

```promql
# Disk usage percentage per partition
system_disk_usage_percent

# Free disk space in GiB per partition
system_disk_free_bytes / (1024^3)

# Disk read/write throughput (bytes/sec)
rate(system_disk_read_bytes_total[1m])
rate(system_disk_write_bytes_total[1m])
```

## 5. Network Metrics

```promql
# Outbound network throughput (KB/s)
rate(system_network_bytes_sent_total[1m]) / 1024

# Inbound network throughput (KB/s)
rate(system_network_bytes_recv_total[1m]) / 1024

# Network errors per second
rate(system_network_errors_in_total[5m]) + rate(system_network_errors_out_total[5m])

# Per-interface inbound traffic (bytes/sec)
rate(system_network_interface_bytes_recv_total[1m])
```

## 6. Alerting & Exporter Self-Health

```promql
# Exporter metric collection duration (ms)
exporter_scrape_duration_seconds * 1000

# Scrape errors in the last 5 minutes
increase(exporter_scrape_errors_total[5m])

# Total alerts received by the webhook receiver
sum(alerts_received_total) by (severity, alertname)
```
