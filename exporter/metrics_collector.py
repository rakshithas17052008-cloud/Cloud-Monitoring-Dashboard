"""System metrics collector using psutil and prometheus_client.

Designed for cross-platform compatibility (Windows 11 and Linux).
"""

from __future__ import annotations

import logging
import platform
import socket
import threading
import time
from typing import Any, Optional

import psutil
from prometheus_client import CollectorRegistry, Counter, Gauge, Info

logger = logging.getLogger(__name__)


class SystemMetricsCollector:
    """Collects host-level CPU, memory, disk, network, and availability metrics."""

    def __init__(self, registry: Optional[CollectorRegistry] = None) -> None:
        self.registry = registry or CollectorRegistry()
        self._lock = threading.Lock()
        self._boot_time = psutil.boot_time()
        self._hostname = socket.gethostname()
        self._last_net_total: Optional[tuple[int, int, int, int, int, int]] = None
        self._last_net_per_nic: dict[str, tuple[int, int]] = {}
        self._last_disk_io: Optional[tuple[int, int]] = None

        # Warm up psutil CPU percent baseline so the first sample is meaningful.
        psutil.cpu_percent(interval=None)
        psutil.cpu_percent(interval=None, percpu=True)

        self._init_metrics()
        self._set_static_info()

    def _init_metrics(self) -> None:
        # System metadata
        self.system_info = Info(
            "system",
            "Static host operating system and Python runtime metadata",
            registry=self.registry,
        )

        # CPU metrics
        self.cpu_usage_percent = Gauge(
            "system_cpu_usage_percent",
            "Overall CPU utilization percentage",
            registry=self.registry,
        )
        self.cpu_core_usage_percent = Gauge(
            "system_cpu_core_usage_percent",
            "Per-core CPU utilization percentage",
            labelnames=("core",),
            registry=self.registry,
        )
        self.cpu_count_logical = Gauge(
            "system_cpu_count_logical",
            "Number of logical CPU cores",
            registry=self.registry,
        )
        self.cpu_count_physical = Gauge(
            "system_cpu_count_physical",
            "Number of physical CPU cores",
            registry=self.registry,
        )
        self.cpu_frequency_mhz = Gauge(
            "system_cpu_frequency_mhz",
            "Current CPU frequency in MHz",
            registry=self.registry,
        )

        # Memory metrics
        self.memory_total_bytes = Gauge(
            "system_memory_total_bytes",
            "Total physical RAM in bytes",
            registry=self.registry,
        )
        self.memory_used_bytes = Gauge(
            "system_memory_used_bytes",
            "Used physical RAM in bytes",
            registry=self.registry,
        )
        self.memory_available_bytes = Gauge(
            "system_memory_available_bytes",
            "Available physical RAM in bytes",
            registry=self.registry,
        )
        self.memory_usage_percent = Gauge(
            "system_memory_usage_percent",
            "Physical RAM utilization percentage",
            registry=self.registry,
        )
        self.swap_total_bytes = Gauge(
            "system_swap_total_bytes",
            "Total swap/pagefile size in bytes",
            registry=self.registry,
        )
        self.swap_used_bytes = Gauge(
            "system_swap_used_bytes",
            "Used swap/pagefile size in bytes",
            registry=self.registry,
        )
        self.swap_usage_percent = Gauge(
            "system_swap_usage_percent",
            "Swap/pagefile utilization percentage",
            registry=self.registry,
        )

        # Disk metrics
        disk_labels = ("device", "mountpoint", "fstype")
        self.disk_total_bytes = Gauge(
            "system_disk_total_bytes",
            "Total disk partition capacity in bytes",
            labelnames=disk_labels,
            registry=self.registry,
        )
        self.disk_used_bytes = Gauge(
            "system_disk_used_bytes",
            "Used disk partition space in bytes",
            labelnames=disk_labels,
            registry=self.registry,
        )
        self.disk_free_bytes = Gauge(
            "system_disk_free_bytes",
            "Free disk partition space in bytes",
            labelnames=disk_labels,
            registry=self.registry,
        )
        self.disk_usage_percent = Gauge(
            "system_disk_usage_percent",
            "Disk partition utilization percentage",
            labelnames=disk_labels,
            registry=self.registry,
        )
        self.disk_read_bytes_total = Counter(
            "system_disk_read_bytes",
            "Cumulative bytes read from disk",
            registry=self.registry,
        )
        self.disk_write_bytes_total = Counter(
            "system_disk_write_bytes",
            "Cumulative bytes written to disk",
            registry=self.registry,
        )

        # Network metrics
        self.net_bytes_sent_total = Counter(
            "system_network_bytes_sent",
            "Cumulative network bytes sent across all interfaces",
            registry=self.registry,
        )
        self.net_bytes_recv_total = Counter(
            "system_network_bytes_recv",
            "Cumulative network bytes received across all interfaces",
            registry=self.registry,
        )
        self.net_packets_sent_total = Counter(
            "system_network_packets_sent",
            "Cumulative network packets sent across all interfaces",
            registry=self.registry,
        )
        self.net_packets_recv_total = Counter(
            "system_network_packets_recv",
            "Cumulative network packets received across all interfaces",
            registry=self.registry,
        )
        self.net_errors_in_total = Counter(
            "system_network_errors_in",
            "Cumulative incoming network errors",
            registry=self.registry,
        )
        self.net_errors_out_total = Counter(
            "system_network_errors_out",
            "Cumulative outgoing network errors",
            registry=self.registry,
        )
        self.net_iface_bytes_sent_total = Counter(
            "system_network_interface_bytes_sent",
            "Cumulative bytes sent per network interface",
            labelnames=("interface",),
            registry=self.registry,
        )
        self.net_iface_bytes_recv_total = Counter(
            "system_network_interface_bytes_recv",
            "Cumulative bytes received per network interface",
            labelnames=("interface",),
            registry=self.registry,
        )

        # Uptime & processes
        self.boot_time_seconds = Gauge(
            "system_boot_time_seconds",
            "System boot time as Unix epoch timestamp",
            registry=self.registry,
        )
        self.uptime_seconds = Gauge(
            "system_uptime_seconds",
            "System uptime in seconds",
            registry=self.registry,
        )
        self.process_count = Gauge(
            "system_process_count",
            "Total number of running processes",
            registry=self.registry,
        )

        # Exporter self-monitoring & service health
        self.exporter_up = Gauge(
            "exporter_up",
            "1 if the custom Python exporter is healthy and collecting metrics",
            registry=self.registry,
        )
        self.scrape_duration_seconds = Gauge(
            "exporter_scrape_duration_seconds",
            "Duration of the most recent metric collection cycle in seconds",
            registry=self.registry,
        )
        self.scrape_errors_total = Counter(
            "exporter_scrape_errors",
            "Total errors encountered while collecting system metrics",
            registry=self.registry,
        )
        self.service_availability = Gauge(
            "service_availability_status",
            "Availability status of monitored services (1=up, 0=down)",
            labelnames=("service", "host"),
            registry=self.registry,
        )
        self.alerts_received_total = Counter(
            "alerts_received",
            "Total alert webhook notifications received from Alertmanager",
            labelnames=("severity", "alertname"),
            registry=self.registry,
        )

    def _set_static_info(self) -> None:
        self.system_info.info(
            {
                "hostname": self._hostname,
                "os": platform.system(),
                "release": platform.release(),
                "version": platform.version(),
                "architecture": platform.machine(),
                "python_version": platform.python_version(),
            }
        )
        self.boot_time_seconds.set(self._boot_time)
        self.cpu_count_logical.set(psutil.cpu_count(logical=True) or 0)
        self.cpu_count_physical.set(psutil.cpu_count(logical=False) or 0)
        self.exporter_up.set(1)
        self.service_availability.labels(service="python_exporter", host=self._hostname).set(1)

    @staticmethod
    def _inc_delta(counter: Counter, current: int, previous: Optional[int], **labels: str) -> int:
        if previous is not None and current >= previous:
            delta = current - previous
            if delta > 0:
                target = counter.labels(**labels) if labels else counter
                target.inc(delta)
        return current

    def _collect_cpu(self) -> None:
        self.cpu_usage_percent.set(psutil.cpu_percent(interval=None))
        for idx, value in enumerate(psutil.cpu_percent(interval=None, percpu=True)):
            self.cpu_core_usage_percent.labels(core=f"cpu{idx}").set(value)

        freq = psutil.cpu_freq()
        if freq is not None and freq.current is not None:
            self.cpu_frequency_mhz.set(freq.current)

    def _collect_memory(self) -> None:
        vm = psutil.virtual_memory()
        self.memory_total_bytes.set(vm.total)
        self.memory_used_bytes.set(vm.used)
        self.memory_available_bytes.set(vm.available)
        self.memory_usage_percent.set(vm.percent)

        swap = psutil.swap_memory()
        self.swap_total_bytes.set(swap.total)
        self.swap_used_bytes.set(swap.used)
        self.swap_usage_percent.set(swap.percent)

    def _collect_disk(self) -> None:
        for part in psutil.disk_partitions(all=False):
            # On Windows, removable/optical drives may raise PermissionError or OSError.
            if "cdrom" in part.opts.lower() or not part.fstype:
                continue
            try:
                usage = psutil.disk_usage(part.mountpoint)
            except (PermissionError, OSError) as exc:
                logger.debug("Skipping inaccessible partition %s: %s", part.mountpoint, exc)
                continue

            labels = {
                "device": part.device,
                "mountpoint": part.mountpoint,
                "fstype": part.fstype,
            }
            self.disk_total_bytes.labels(**labels).set(usage.total)
            self.disk_used_bytes.labels(**labels).set(usage.used)
            self.disk_free_bytes.labels(**labels).set(usage.free)
            self.disk_usage_percent.labels(**labels).set(usage.percent)

        disk_io = psutil.disk_io_counters()
        if disk_io is not None:
            curr = (disk_io.read_bytes, disk_io.write_bytes)
            if self._last_disk_io is not None:
                self._inc_delta(self.disk_read_bytes_total, curr[0], self._last_disk_io[0])
                self._inc_delta(self.disk_write_bytes_total, curr[1], self._last_disk_io[1])
            self._last_disk_io = curr

    def _collect_network(self) -> None:
        net = psutil.net_io_counters()
        if net is not None:
            curr = (
                net.bytes_sent,
                net.bytes_recv,
                net.packets_sent,
                net.packets_recv,
                net.errin,
                net.errout,
            )
            if self._last_net_total is not None:
                self._inc_delta(self.net_bytes_sent_total, curr[0], self._last_net_total[0])
                self._inc_delta(self.net_bytes_recv_total, curr[1], self._last_net_total[1])
                self._inc_delta(self.net_packets_sent_total, curr[2], self._last_net_total[2])
                self._inc_delta(self.net_packets_recv_total, curr[3], self._last_net_total[3])
                self._inc_delta(self.net_errors_in_total, curr[4], self._last_net_total[4])
                self._inc_delta(self.net_errors_out_total, curr[5], self._last_net_total[5])
            self._last_net_total = curr

        per_nic = psutil.net_io_counters(pernic=True)
        for iface, stats in per_nic.items():
            prev_nic = self._last_net_per_nic.get(iface)
            if prev_nic is not None:
                self._inc_delta(
                    self.net_iface_bytes_sent_total, stats.bytes_sent, prev_nic[0], interface=iface
                )
                self._inc_delta(
                    self.net_iface_bytes_recv_total, stats.bytes_recv, prev_nic[1], interface=iface
                )
            self._last_net_per_nic[iface] = (stats.bytes_sent, stats.bytes_recv)

    def _collect_uptime_and_processes(self) -> None:
        now = time.time()
        self.uptime_seconds.set(max(0.0, now - self._boot_time))
        self.process_count.set(len(psutil.pids()))

    def collect(self) -> dict[str, Any]:
        """Run a full collection cycle safely and return summary metadata."""
        start = time.perf_counter()
        errors: list[str] = []

        with self._lock:
            for name, fn in (
                ("cpu", self._collect_cpu),
                ("memory", self._collect_memory),
                ("disk", self._collect_disk),
                ("network", self._collect_network),
                ("uptime", self._collect_uptime_and_processes),
            ):
                try:
                    fn()
                except Exception as exc:  # pragma: no cover - defensive runtime guard
                    errors.append(f"{name}: {exc}")
                    self.scrape_errors_total.inc()
                    logger.warning("Error collecting %s metrics: %s", name, exc)

            duration = time.perf_counter() - start
            self.scrape_duration_seconds.set(duration)
            status = 1 if not errors else 0
            self.exporter_up.set(1)
            self.service_availability.labels(service="python_exporter", host=self._hostname).set(1)

        return {
            "duration_seconds": round(duration, 4),
            "errors": errors,
            "healthy": status == 1,
            "hostname": self._hostname,
        }

    def record_alert(self, severity: str, alertname: str) -> None:
        """Increment alert counter for an incoming Alertmanager webhook payload."""
        self.alerts_received_total.labels(
            severity=(severity or "unknown").lower(),
            alertname=alertname or "unknown",
        ).inc()
