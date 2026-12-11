"""Placeholder answers the API serves while a dependency still raises ``NotImplementedError``.

These are deliberately plain: they keep every route's shape valid so the UI can be built and
tested before the explain/engine code lands. They never replace real output once it exists
(see ``adapters``), and they never claim to be more than placeholders.
"""

from __future__ import annotations

import html
import ipaddress

from delvara.models import (
    AnalysisResult,
    Answer,
    DeviceRisk,
    Explanation,
    Finding,
    FindingCode,
    Lang,
    Priority,
    ScanDiff,
    ScopeDecision,
)

# Short neutral titles only; the real wording (summary, steps, references) is the explain track's.
_TITLES: dict[FindingCode, tuple[str, str]] = {
    FindingCode.TELNET_OPEN: ("Telnet is open", "Telnet este deschis"),
    FindingCode.RDP_EXPOSED: ("Remote Desktop is reachable", "Remote Desktop este accesibil"),
    FindingCode.VNC_EXPOSED: (
        "VNC remote control is reachable",
        "Controlul la distanță VNC este accesibil",
    ),  # noqa: E501
    FindingCode.DB_EXPOSED: ("A database is reachable", "O bază de date este accesibilă"),
    FindingCode.CAMERA_STREAM_EXPOSED: (
        "Camera stream is reachable",
        "Fluxul camerei este accesibil",
    ),  # noqa: E501
    FindingCode.OUTDATED_SERVICE: ("Outdated software version", "Versiune de software învechită"),
    FindingCode.FTP_CLEARTEXT: ("FTP sends data unencrypted", "FTP trimite datele necriptat"),
    FindingCode.HTTP_ADMIN_CLEARTEXT: (
        "Admin page without encryption",
        "Pagină de administrare fără criptare",
    ),  # noqa: E501
    FindingCode.SMB_EXPOSED: (
        "File sharing (SMB) is reachable",
        "Partajarea de fișiere (SMB) este accesibilă",
    ),  # noqa: E501
    FindingCode.MQTT_EXPOSED: (
        "MQTT smart-home broker is reachable",
        "Brokerul MQTT este accesibil",
    ),  # noqa: E501
    FindingCode.UPNP_EXPOSED: ("UPnP is enabled", "UPnP este activat"),
    FindingCode.SNMP_EXPOSED: ("SNMP is reachable", "SNMP este accesibil"),
    FindingCode.PRINTER_RAW_EXPOSED: (
        "Printer accepts raw print jobs",
        "Imprimanta acceptă tipărire directă",
    ),  # noqa: E501
    FindingCode.UNKNOWN_DEVICE: ("Unknown device", "Dispozitiv necunoscut"),
    FindingCode.SSH_OPEN: ("SSH is open", "SSH este deschis"),
}


def explanation(code: FindingCode, lang: Lang) -> Explanation:
    en, ro = _TITLES[code]
    if lang == "ro":
        return Explanation(
            code=code,
            lang="ro",
            title=ro,
            summary="Explicația detaliată nu este încă disponibilă.",
            steps=["Verifică setările dispozitivului și oprește serviciul dacă nu îl folosești."],
        )
    return Explanation(
        code=code,
        lang="en",
        title=en,
        summary="The detailed explanation is not available yet.",
        steps=["Check the device settings and turn the service off if you do not use it."],
    )


def _ip_key(ip: str) -> tuple[int, int | str]:
    try:
        return (0, int(ipaddress.ip_address(ip)))
    except ValueError:
        return (1, ip)


def finding_sort_key(f: Finding) -> tuple:
    """Contract §7 order for ``/findings``: points desc, ip, port (empty port last)."""
    return (-f.points, _ip_key(f.ip), f.port is None, f.port or 0, f.code.value)


def rank(result: AnalysisResult, lang: Lang) -> Priority:
    """Sum points per device; ties broken by number of findings, then IP."""
    by_ip: dict[str, list[Finding]] = {}
    for f in result.findings:
        by_ip.setdefault(f.ip, []).append(f)
    types = {d.ip: d.device_type for d in result.devices}
    ordered = sorted(
        by_ip.items(),
        key=lambda kv: (-sum(f.points for f in kv[1]), -len(kv[1]), _ip_key(kv[0])),
    )
    ranking = [
        DeviceRisk(
            ip=ip,
            device_type=types.get(ip, "unknown"),
            risk_points=sum(f.points for f in findings),
            findings=sorted(findings, key=finding_sort_key),
            rank=i + 1,
        )
        for i, (ip, findings) in enumerate(ordered)
    ]
    top = ranking[0] if ranking and ranking[0].risk_points > 0 else None
    first_fix = top.findings[0] if top else None
    return Priority(
        most_dangerous=top,
        first_fix=first_fix,
        explanation=explanation(first_fix.code, lang) if first_fix else None,
        ranking=ranking,
    )


def answer(question: str, result: AnalysisResult, lang: Lang) -> Answer:
    text = (
        "Scanarea nu poate răspunde la această întrebare."
        if lang == "ro"
        else "The scan cannot answer this."
    )
    return Answer(text=text, grounded=False, source="rules", evidence=[])


def diff(prev: AnalysisResult, curr: AnalysisResult, prev_id: int, curr_id: int) -> ScanDiff:
    """Scores only; the device/port/finding lists come from ``history.diff``."""
    return ScanDiff(
        prev_scan_id=prev_id,
        curr_scan_id=curr_id,
        new_devices=[],
        removed_devices=[],
        opened_ports=[],
        closed_ports=[],
        new_findings=[],
        resolved_findings=[],
        score_prev=prev.score,
        score_curr=curr.score,
        alerts=[],
    )


def check_scope(target: str, allowlist: list[str]) -> ScopeDecision:
    """Conservative stand-in for ``scanner.guard.check_scope``: refuses unless provably in scope."""

    def refuse(en: str, ro: str) -> ScopeDecision:
        return ScopeDecision(
            allowed=False, target=target, allowlist=allowlist, reason_en=en, reason_ro=ro
        )

    try:
        net = ipaddress.ip_network(target.strip(), strict=False)
    except ValueError:
        return refuse(
            "Refused: the target is not a valid IP address or subnet.",
            "Refuzat: ținta nu este o adresă IP sau o subrețea validă.",
        )
    if not net.is_private:
        return refuse(
            "Refused: the target is a public address outside your own network.",
            "Refuzat: ținta este o adresă publică, din afara rețelei tale.",
        )
    for allowed in allowlist:
        try:
            allowed_net = ipaddress.ip_network(allowed, strict=False)
        except ValueError:
            continue
        if net.version == allowed_net.version and net.subnet_of(allowed_net):
            return ScopeDecision(
                allowed=True,
                target=target,
                allowlist=allowlist,
                reason_en=f"Allowed: the target is inside your connected network {allowed}.",
                reason_ro=f"Permis: ținta este în rețeaua la care ești conectat ({allowed}).",
            )
    return refuse(
        "Refused: the target is outside the network you are connected to.",
        "Refuzat: ținta este în afara rețelei la care ești conectat.",
    )


def report(result: AnalysisResult, scan_diff: ScanDiff | None, lang: Lang) -> str:
    """Minimal escaped HTML page; the real one-page report is ``explain.report``."""
    ro = lang == "ro"
    e = html.escape
    title = "Raport Delvara" if ro else "Delvara report"
    score_label = "Scor" if ro else "Score"
    score = "EROARE" if ro and not result.ok else "ERROR" if not result.ok else str(result.score)
    rows = "".join(
        f"<tr><td>{e(f.ip)}</td><td>{'' if f.port is None else f.port}</td>"
        f"<td>{e(f.code.value)}</td><td>{e(f.severity.value)}</td><td>{e(f.evidence)}</td></tr>"
        for f in sorted(result.findings, key=finding_sort_key)
    )
    head = (
        "<tr><th>IP</th><th>Port</th><th>Cod</th><th>Severitate</th><th>Dovadă</th></tr>"
        if ro
        else "<tr><th>IP</th><th>Port</th><th>Code</th><th>Severity</th><th>Evidence</th></tr>"
    )
    note = (
        "Raport provizoriu: explicațiile complete nu sunt încă disponibile."
        if ro
        else "Provisional report: full explanations are not available yet."
    )
    return (
        f'<!doctype html><html lang="{lang}"><head><meta charset="utf-8">'
        f"<title>{title}</title></head><body>"
        f"<h1>{title}: {e(result.file)}</h1><p>{score_label}: {score}</p>"
        f"<p>{note}</p><table>{head}{rows}</table></body></html>"
    )
