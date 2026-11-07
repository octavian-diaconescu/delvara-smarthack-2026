"""Catalog rules (owner: engine): devices -> findings, using ``delvara.catalog``.

Decisions come from nmap's service name and exact ``open`` state, never the port number.
The port is only reported, except for choosing the one SMB row per device.
"""

from __future__ import annotations

import ipaddress
import re

from delvara.catalog import (
    ADMIN_TITLE_WORDS,
    CATALOG,
    DB_SERVICES,
    OUTDATED,
    SMB_SERVICES,
    OutdatedRule,
)
from delvara.models import Device, Finding, FindingCode, Port

_SERVICE_CODES: dict[str, FindingCode] = {
    "telnet": FindingCode.TELNET_OPEN,
    "ms-wbt-server": FindingCode.RDP_EXPOSED,
    "vnc": FindingCode.VNC_EXPOSED,
    "rtsp": FindingCode.CAMERA_STREAM_EXPOSED,
    "ftp": FindingCode.FTP_CLEARTEXT,
    "mqtt": FindingCode.MQTT_EXPOSED,
    "jetdirect": FindingCode.PRINTER_RAW_EXPOSED,
    "ssh": FindingCode.SSH_OPEN,
    **dict.fromkeys(DB_SERVICES, FindingCode.DB_EXPOSED),
}
_UDP_SERVICE_CODES: dict[str, FindingCode] = {
    "upnp": FindingCode.UPNP_EXPOSED,
    "snmp": FindingCode.SNMP_EXPOSED,
}
_VERSION_RE = re.compile(r"\s*(\d+(?:\.\d+)*)(\.[xX])?")
_VERSION_RANGE_RE = re.compile(r"\s-\s")


def apply_rules(devices: list[Device], file_name: str) -> list[Finding]:
    """Findings for one file, in the released CSV order."""
    findings = [f for device in devices for f in _device_findings(device, file_name)]
    return sorted(findings, key=_finding_order)


def parse_version(text: str | None) -> tuple[int, ...] | None:
    """``8.4p1 Debian 5`` -> ``(8, 4)``; ``3.X`` -> ``(3,)``; ``3.X - 4.X`` or no number -> None."""
    if not text or _VERSION_RANGE_RE.search(text):
        return None
    match = _VERSION_RE.match(text)
    return tuple(int(part) for part in match.group(1).split(".")) if match else None


def outdated_rule(port: Port) -> OutdatedRule | None:
    """The outdated-list line this port's product and version match, if any."""
    version = parse_version(port.version)
    if version is None or not port.product:
        return None
    product = port.product.casefold()
    for rule in OUTDATED:
        if product.startswith(rule.product_match.casefold()) and _matches(rule, version):
            return rule
    return None


def _matches(rule: OutdatedRule, version: tuple[int, ...]) -> bool:
    if rule.exact is not None:
        return version == rule.exact
    limit = rule.max_version
    head = version[: len(limit)]
    if len(head) < len(limit) and head == limit[: len(head)]:
        return False  # "7" against "<= 7.3": the version is not definite enough to say
    return head <= limit


def _device_findings(device: Device, file_name: str) -> list[Finding]:
    open_ports = [port for port in device.ports if port.is_open]
    findings: list[Finding] = []

    def add(code: FindingCode, port: Port | None, evidence: str) -> None:
        entry = CATALOG[code]
        findings.append(
            Finding(
                file=file_name,
                ip=device.ip,
                port=port.number if port else None,
                code=code,
                severity=entry.severity,
                points=entry.points,
                evidence=evidence,
                protocol=port.protocol if port else None,
            )
        )

    for port in open_ports:
        code = _service_code(port)
        if code is not None:
            add(code, port, _describe(port))
        rule = outdated_rule(port)
        if rule is not None:
            add(FindingCode.OUTDATED_SERVICE, port, f"{_describe(port)} ({rule.label})")

    smb_port = _smb_port(open_ports)
    if smb_port is not None:
        add(FindingCode.SMB_EXPOSED, smb_port, _describe(smb_port))

    if open_ports and device.vendor is None and device.hostname is None:
        add(FindingCode.UNKNOWN_DEVICE, None, f"{len(open_ports)} open port(s), no vendor or name")
    return findings


def _service_code(port: Port) -> FindingCode | None:
    service = port.service or ""
    if service in _SERVICE_CODES:
        return _SERVICE_CODES[service]
    if service in _UDP_SERVICE_CODES and port.protocol == "udp":
        return _UDP_SERVICE_CODES[service]
    if service == "http" and port.tunnel != "ssl" and _has_admin_title(port):
        return FindingCode.HTTP_ADMIN_CLEARTEXT
    return None


def _has_admin_title(port: Port) -> bool:
    title = port.scripts.get("http-title", "").casefold()
    return any(word in title for word in ADMIN_TITLE_WORDS)


def _smb_port(open_ports: list[Port]) -> Port | None:
    smb_ports = [port for port in open_ports if port.service in SMB_SERVICES]
    for number in (445, 139):
        for port in smb_ports:
            if port.number == number:
                return port
    return min(smb_ports, key=lambda port: port.number, default=None)


def _describe(port: Port) -> str:
    software = " ".join(part for part in (port.product, port.version) if part)
    title = port.scripts.get("http-title")
    text = f"{port.protocol}/{port.number} {port.service or 'unknown'}"
    return " ".join(part for part in (text, software, f'"{title}"' if title else "") if part)


def _finding_order(finding: Finding) -> tuple[int, bool, int, bool, str, str]:
    return (
        int(ipaddress.IPv4Address(finding.ip)),
        finding.port is None,
        finding.port or 0,
        finding.code is FindingCode.OUTDATED_SERVICE,
        finding.protocol or "",
        finding.code.value,
    )
