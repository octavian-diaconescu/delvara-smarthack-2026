"""FR-10/FR-13: diff two scans. Devices are matched by IP, findings by (ip, port, code)."""

from __future__ import annotations

import ipaddress

from delvara.models import Alert, AnalysisResult, Device, Finding, PortRef, ScanDiff


def _ipkey(ip: str) -> tuple[int, int, str]:
    try:
        addr = ipaddress.ip_address(ip)
        return (addr.version, int(addr), ip)
    except ValueError:
        return (9, 0, ip)


def _devices(result: AnalysisResult) -> dict[str, Device]:
    if not result.ok:
        return {}
    return {d.ip: d for d in result.devices}


def _ports(devices: dict[str, Device]) -> dict[tuple[str, str, int], PortRef]:
    refs: dict[tuple[str, str, int], PortRef] = {}
    for ip, dev in devices.items():
        for p in dev.ports:
            if p.is_open:
                refs[(ip, p.protocol, p.number)] = PortRef(
                    ip=ip, port=p.number, protocol=p.protocol, service=p.service
                )
    return refs


def _findings(result: AnalysisResult) -> dict[tuple[str, int | None, str], Finding]:
    if not result.ok:
        return {}
    return {(f.ip, f.port, f.code.value): f for f in result.findings}


def _port_sort(ref: PortRef) -> tuple[tuple[int, int, str], str, int]:
    return (_ipkey(ref.ip), ref.protocol, ref.port)


def _finding_sort(f: Finding) -> tuple[tuple[int, int, str], int, int, str]:
    return (_ipkey(f.ip), 1 if f.port is None else 0, f.port or 0, f.code.value)


def _new_device_alert(dev: Device) -> Alert:
    extra = [x for x in (dev.vendor, dev.hostname) if x]
    if dev.device_type.value != "unknown":
        extra.append(dev.device_type.value)
    suffix = f" ({', '.join(extra)})" if extra else ""
    return Alert(
        kind="new_device",
        ip=dev.ip,
        message_en=f"New device on the network: {dev.ip}{suffix}.",
        message_ro=f"Dispozitiv nou în rețea: {dev.ip}{suffix}.",
    )


def _new_port_alert(ref: PortRef) -> Alert:
    svc = f" ({ref.service})" if ref.service else ""
    spec = f"{ref.protocol}/{ref.port}{svc}"
    return Alert(
        kind="new_port",
        ip=ref.ip,
        port=ref.port,
        message_en=f"New open port on {ref.ip}: {spec}.",
        message_ro=f"Port nou deschis pe {ref.ip}: {spec}.",
    )


def diff(prev: AnalysisResult, curr: AnalysisResult, prev_id: int, curr_id: int) -> ScanDiff:
    pdev, cdev = _devices(prev), _devices(curr)
    new_ips = sorted(set(cdev) - set(pdev), key=_ipkey)
    removed_ips = sorted(set(pdev) - set(cdev), key=_ipkey)

    pports, cports = _ports(pdev), _ports(cdev)
    opened = sorted((cports[k] for k in cports.keys() - pports.keys()), key=_port_sort)
    closed = sorted((pports[k] for k in pports.keys() - cports.keys()), key=_port_sort)

    pf, cf = _findings(prev), _findings(curr)
    new_f = sorted((cf[k] for k in cf.keys() - pf.keys()), key=_finding_sort)
    resolved_f = sorted((pf[k] for k in pf.keys() - cf.keys()), key=_finding_sort)

    alerts = [_new_device_alert(cdev[ip]) for ip in new_ips]
    alerts += [_new_port_alert(ref) for ref in opened]

    return ScanDiff(
        prev_scan_id=prev_id,
        curr_scan_id=curr_id,
        new_devices=new_ips,
        removed_devices=removed_ips,
        opened_ports=opened,
        closed_ports=closed,
        new_findings=new_f,
        resolved_findings=resolved_f,
        score_prev=prev.score if prev.ok else None,
        score_curr=curr.score if curr.ok else None,
        alerts=alerts,
    )
