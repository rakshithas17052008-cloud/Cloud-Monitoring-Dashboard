"""Unit tests for exporter.metrics_collector."""

from prometheus_client import CollectorRegistry, generate_latest

from exporter.metrics_collector import SystemMetricsCollector


def test_collect_populates_core_metrics() -> None:
    registry = CollectorRegistry()
    collector = SystemMetricsCollector(registry=registry)

    summary = collector.collect()
    assert summary["healthy"] is True
    assert summary["errors"] == []
    assert summary["duration_seconds"] >= 0

    output = generate_latest(registry).decode("utf-8")
    expected_metrics = [
        "system_cpu_usage_percent",
        "system_cpu_count_logical",
        "system_memory_total_bytes",
        "system_memory_used_bytes",
        "system_memory_available_bytes",
        "system_memory_usage_percent",
        "system_disk_usage_percent",
        "system_uptime_seconds",
        "system_process_count",
        "system_network_bytes_sent_total",
        "system_network_bytes_recv_total",
        "exporter_up",
        "exporter_scrape_duration_seconds",
        "service_availability_status",
    ]
    for metric in expected_metrics:
        assert metric in output, f"Expected metric {metric!r} missing from exposition output"


def test_record_alert_increments_counter() -> None:
    registry = CollectorRegistry()
    collector = SystemMetricsCollector(registry=registry)

    collector.record_alert(severity="critical", alertname="TargetDown")
    collector.record_alert(severity="critical", alertname="TargetDown")

    value = registry.get_sample_value(
        "alerts_received_total",
        {"severity": "critical", "alertname": "TargetDown"},
    )
    assert value == 2.0


def test_delta_counter_handles_counter_reset() -> None:
    registry = CollectorRegistry()
    collector = SystemMetricsCollector(registry=registry)

    # First sample sets baseline, second increases, third simulates OS counter reset.
    assert collector._inc_delta(collector.net_bytes_sent_total, 100, None) == 100
    assert collector._inc_delta(collector.net_bytes_sent_total, 250, 100) == 250
    assert collector._inc_delta(collector.net_bytes_sent_total, 50, 250) == 50

    assert registry.get_sample_value("system_network_bytes_sent_total") == 150.0


def test_second_collect_updates_io_counters_without_error() -> None:
    registry = CollectorRegistry()
    collector = SystemMetricsCollector(registry=registry)
    collector.collect()
    second = collector.collect()
    assert second["healthy"] is True
    assert second["errors"] == []
