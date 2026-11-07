"""FR-14: one-page HTML report (plan 02, X8).

Single self-contained page: Jinja2 with autoescape on, inline CSS, no scripts, no external
assets, print-friendly (A4). Shows the score, the most dangerous device and what to fix
first, every finding with its explanation and steps, and an optional before/after table.

Devices are named by label (type + hostname, or type + brand + number), never by IP or
MAC, like everything else the user reads. Scan text (hostnames, banners) is escaped.
"""

from __future__ import annotations

from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from delvara.catalog import CATALOG
from delvara.explain.labels import device_labels
from delvara.explain.ranking import rank
from delvara.explain.service import explain
from delvara.explain.templates import explain_template, generic, load
from delvara.models import AnalysisResult, Finding, Lang, ScanDiff, Severity

_ENV = Environment(
    loader=FileSystemLoader(Path(__file__).parent),
    autoescape=True,
    undefined=StrictUndefined,
    trim_blocks=True,
    lstrip_blocks=True,
)


def _score_class(score: int | None) -> str:
    if score is None:
        return ""
    return "good" if score >= 80 else "mid" if score >= 50 else "bad"


def _texts(lang: Lang) -> dict[str, str]:
    """Every generic string, for the template (only the report_* ones are used)."""
    return dict(load(lang)["generic"])


def _finding_line(finding: Finding, labels: dict[str, str], lang: Lang) -> str:
    label = labels.get(finding.ip) or generic("report_device_gone", lang)
    return f"{label}: {explain_template(finding.code, lang).title}"


def _diff_view(diff: ScanDiff, labels: dict[str, str], lang: Lang) -> dict[str, object]:
    return {
        "score_prev": diff.score_prev,
        "score_curr": diff.score_curr,
        "resolved": [_finding_line(f, labels, lang) for f in diff.resolved_findings],
        "new": [_finding_line(f, labels, lang) for f in diff.new_findings],
        "new_devices": [labels[ip] for ip in diff.new_devices if ip in labels],
    }


def render_report(result: AnalysisResult, diff: ScanDiff | None, lang: Lang) -> str:
    labels = device_labels(result.devices, lang)
    devices = {d.ip: d for d in result.devices}
    footer = generic("report_footer", lang, version=result.analyzer_version, file=result.file)
    context: dict[str, object] = {
        "lang": lang,
        "t": _texts(lang),
        "file": result.file,
        "scan_date": result.scan_started.date().isoformat() if result.scan_started else None,
        "score": result.score,
        "score_class": _score_class(result.score),
        "failed": not result.ok,
        "top": None,
        "rows": [],
        "info": [],
        "diff": _diff_view(diff, labels, lang) if diff is not None else None,
        "footer": footer,
    }
    if not result.ok:
        return _ENV.get_template("report.html.j2").render(**context)

    priority = rank(result, lang)
    if priority.most_dangerous and priority.explanation:
        context["top"] = {
            "device": labels.get(priority.most_dangerous.ip, ""),
            "points": priority.most_dangerous.risk_points,
            "title": priority.explanation.title,
            "step": priority.explanation.steps[0],
        }

    rows: list[dict[str, object]] = []
    by_code: dict[str, dict[str, object]] = {}
    info: list[dict[str, str]] = []
    for risk in priority.ranking:
        for finding in risk.findings:
            label = labels.get(finding.ip, "")
            if finding.severity is Severity.info:  # 0 points: one line, no steps
                info.append({"device": label, "title": explain_template(finding.code, lang).title})
                continue
            row = by_code.get(finding.code.value)
            if row is not None:  # same problem on another device: one row, both devices
                if label not in row["devices"]:
                    row["devices"].append(label)
                continue
            explanation = explain(finding, devices.get(finding.ip), lang)
            row = {
                "devices": [label],
                "title": explanation.title,
                "summary": explanation.summary,
                "steps": explanation.steps,
                "severity": finding.severity.value,
                "points": f"{CATALOG[finding.code].points} {generic('report_points', lang)}",
                "refs": ", ".join(f"{r.framework} {r.id}" for r in explanation.references),
                "llm": explanation.source == "llm",
            }
            by_code[finding.code.value] = row
            rows.append(row)
    context["rows"] = rows
    context["info"] = sorted(info, key=lambda item: item["device"])
    return _ENV.get_template("report.html.j2").render(**context)
