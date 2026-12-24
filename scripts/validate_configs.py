"""Validate all YAML and JSON configuration files in the repository."""

from __future__ import annotations

import json
from pathlib import Path
import sys

import yaml

ROOT = Path(__file__).resolve().parent.parent

YAML_FILES = [
    ROOT / "prometheus" / "prometheus.yml",
    ROOT / "prometheus" / "prometheus.windows.yml",
    ROOT / "prometheus" / "rules" / "alert_rules.yml",
    ROOT / "alertmanager" / "alertmanager.yml",
    ROOT / "alertmanager" / "alertmanager.windows.yml",
    ROOT / "grafana" / "provisioning" / "datasources" / "prometheus.yml",
    ROOT / "grafana" / "provisioning" / "dashboards" / "dashboards.yml",
    ROOT / "grafana" / "windows" / "provisioning" / "datasources" / "prometheus.yml",
    ROOT / "grafana" / "windows" / "provisioning" / "dashboards" / "dashboards.yml",
    ROOT / "docker-compose.yml",
]

JSON_FILES = [
    ROOT / "grafana" / "dashboards" / "system_overview.json",
]


def validate_all() -> list[str]:
    errors: list[str] = []

    for path in YAML_FILES:
        if not path.exists():
            errors.append(f"Missing YAML file: {path}")
            continue
        try:
            data = yaml.safe_load(path.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                errors.append(f"YAML root must be a mapping: {path}")
        except yaml.YAMLError as exc:
            errors.append(f"Invalid YAML in {path}: {exc}")

    for path in JSON_FILES:
        if not path.exists():
            errors.append(f"Missing JSON file: {path}")
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                errors.append(f"JSON root must be an object: {path}")
        except json.JSONDecodeError as exc:
            errors.append(f"Invalid JSON in {path}: {exc}")

    return errors


def main() -> int:
    errors = validate_all()
    if errors:
        for err in errors:
            print(f"[FAIL] {err}")
        return 1
    print(f"[OK] Validated {len(YAML_FILES)} YAML files and {len(JSON_FILES)} JSON files.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
