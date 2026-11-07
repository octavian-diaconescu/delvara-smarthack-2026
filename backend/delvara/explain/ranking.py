"""Most dangerous device / what to fix first (plan 02, X4).

* Device risk = sum of the points of its findings.
* Order: risk points desc, then highest severity, then more findings, then IP ascending.
* ``first_fix`` = the highest-points finding of the top device (tie: catalog order, then
  port); ``explanation`` = ``explain(first_fix)``.
* A result with no findings (or a failed parse) gives all ``None`` and an empty ranking.

Deterministic: the same result always gives the same priority.
"""

from __future__ import annotations

from delvara.catalog import CATALOG
from delvara.explain.labels import device_type_of, ip_sort_key
from delvara.explain.service import explain
from delvara.models import (
    AnalysisResult,
    Device,
    DeviceRisk,
    DeviceType,
    Finding,
    FindingCode,
    Lang,
    Priority,
    Severity,
)

SEVERITY_RANK = {Severity.high: 3, Severity.medium: 2, Severity.low: 1, Severity.info: 0}
CATALOG_ORDER = {code: i for i, code in enumerate(CATALOG)}


def _points(finding: Finding) -> int:
    return CATALOG[finding.code].points


def _device_order_key(ip: str, findings: list[Finding]):
    return (
        -sum(_points(f) for f in findings),
        -max(SEVERITY_RANK[CATALOG[f.code].severity] for f in findings),
        -len(findings),
        ip_sort_key(ip),
    )


def _fix_order_key(finding: Finding):
    port = finding.port if finding.port is not None else -1
    return (-_points(finding), CATALOG_ORDER[FindingCode(finding.code)], port)


def device_ranking(result: AnalysisResult) -> list[DeviceRisk]:
    """Every device that has at least one finding, most dangerous first."""
    by_ip: dict[str, list[Finding]] = {}
    for finding in result.findings:
        by_ip.setdefault(finding.ip, []).append(finding)
    devices = {d.ip: d for d in result.devices}

    ordered = sorted(by_ip.items(), key=lambda item: _device_order_key(*item))
    return [
        DeviceRisk(
            ip=ip,
            device_type=device_type_of(devices[ip]) if ip in devices else DeviceType.unknown,
            risk_points=sum(_points(f) for f in findings),
            findings=sorted(findings, key=_fix_order_key),
            rank=position,
        )
        for position, (ip, findings) in enumerate(ordered, start=1)
    ]


def rank(result: AnalysisResult, lang: Lang) -> Priority:
    ranking = device_ranking(result) if result.ok else []
    if not ranking:
        return Priority(most_dangerous=None, first_fix=None, explanation=None, ranking=[])
    top = ranking[0]
    first_fix = top.findings[0]
    device: Device | None = next((d for d in result.devices if d.ip == top.ip), None)
    return Priority(
        most_dangerous=top,
        first_fix=first_fix,
        explanation=explain(first_fix, device, lang),
        ranking=ranking,
    )
