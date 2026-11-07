"""Catalog rules (owner: engine): devices -> findings, using ``delvara.catalog``."""

from __future__ import annotations

from delvara.models import Device, Finding


def apply_rules(devices: list[Device], file_name: str) -> list[Finding]:
    raise NotImplementedError("engine: apply_rules")
