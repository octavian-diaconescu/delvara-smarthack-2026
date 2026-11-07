"""Generate the mock ``AnalysisResult`` JSON files (contract, docs/plans/00-contract.md §9).

Findings and their order come from ``expected_findings.csv``; scores are computed with
``delvara.catalog.score`` and checked against ``expected_scores.csv``. Device data below
was read from the Validation XMLs by hand (there is no parser yet). MACs are masked here
(``AA:BB:CC:XX:XX:XX``); the full MAC never appears in a mock. ``device_type`` is the
expected guess, so the UI can show types before the explain track lands.

Run from the repo root:

    uv run --project backend python tests/fixtures/mocks/generate_mocks.py

Engine task E6 later regenerates these from ``analyze_file``; they must not change in
substance.
"""

from __future__ import annotations

import csv
import sys
from datetime import UTC, datetime
from pathlib import Path

from delvara import __version__
from delvara.catalog import CATALOG, score
from delvara.models import (
    AnalysisResult,
    Device,
    DeviceType,
    Finding,
    FindingCode,
    Port,
)

ROOT = Path(__file__).resolve().parents[3]
VALIDATION = ROOT / "tests" / "fixtures" / "validation" / "public_validation_set"
MOCKS = Path(__file__).resolve().parent

ARGS = "nmap -sS -sU -sV --script http-title -oX {} 192.168.1.0/24"


def mask(mac: str) -> str:
    """Keep the vendor prefix (OUI), hide the device-specific half."""
    return ":".join(mac.upper().split(":")[:3] + ["XX", "XX", "XX"])


def p(
    number: int,
    service: str | None,
    *,
    protocol: str = "tcp",
    state: str = "open",
    product: str | None = None,
    version: str | None = None,
    tunnel: str | None = None,
    extrainfo: str | None = None,
    title: str | None = None,
) -> Port:
    return Port(
        number=number,
        protocol=protocol,
        state=state,
        service=service,
        product=product,
        version=version,
        tunnel=tunnel,
        extrainfo=extrainfo,
        scripts={"http-title": title} if title is not None else {},
    )


def d(
    ip: str,
    mac: str | None,
    vendor: str | None,
    hostname: str | None,
    device_type: DeviceType,
    ports: list[Port],
) -> Device:
    return Device(
        ip=ip,
        mac_masked=mask(mac) if mac else None,
        vendor=vendor,
        hostname=hostname,
        device_type=device_type,
        ports=ports,
    )


T = DeviceType

# file -> (nmaprun@start, nmaprun@args output name, devices)
SCANS: dict[str, tuple[int, str, list[Device]]] = {
    "V1_home_basic.xml": (1793603810, "V1_home_basic.xml", [
        d("192.168.1.1", "50:C7:BF:39:0C:8C", "TP-Link", "router.lan", T.router, [
            p(53, "domain", product="dnsmasq", version="2.89"),
            p(80, "http", product="lighttpd", title="Router Login"),
            p(443, "http", product="lighttpd", tunnel="ssl", title="Router Login"),
        ]),
        d("192.168.1.20", "F8:BC:12:7D:72:47", "Dell", "laptop-ana", T.laptop, []),
        d("192.168.1.35", "8C:79:F5:34:2C:D8", "Samsung", "galaxy-s23", T.phone, []),
    ]),
    "V2_smart_home.xml": (1793524165, "V2_smart_home.xml", [
        d("192.168.1.1", "50:C7:BF:0F:2F:6F", "TP-Link", "router.lan", T.router, [
            p(80, "http", product="lighttpd", title="TP-Link Router Admin"),
            p(1900, "upnp", protocol="udp", product="MiniUPnP", version="2.1"),
        ]),
        d("192.168.1.40", "C0:56:E3:77:0D:65", "Hikvision", "ipcam", T.camera, [
            p(80, "http", product="Hikvision IP camera httpd", title="Camera Web Login"),
            p(554, "rtsp", product="Hikvision 7513 POE IP camera rtspd"),
        ]),
        d("192.168.1.41", "B8:27:EB:D6:70:E5", "Raspberry Pi Foundation", "smarthub",
          T.smart_hub, [
            p(1883, "mqtt", product="Mosquitto", version="2.0.18"),
        ]),
        d("192.168.1.50", "F4:F5:D8:8E:03:51", "Google", "living-room-tv", T.smart_tv, [
            p(8008, "http", product="Google Chromecast httpd"),
            p(8009, "ajp13"),
        ]),
    ]),
    "V3_small_office.xml": (1793611506, "V3_small_office.xml", [
        d("192.168.1.10", "3C:D9:2B:D8:AE:8E", "HP", "office-printer", T.printer, [
            p(631, "ipp", product="CUPS", version="2.4"),
            p(9100, "jetdirect"),
        ]),
        d("192.168.1.20", "00:11:32:4F:6E:AC", "Synology", "nas", T.nas, [
            p(22, "ssh", product="OpenSSH", version="8.9p1"),
            p(139, "netbios-ssn", product="Samba smbd", version="4.15"),
            p(445, "microsoft-ds", product="Samba smbd", version="4.15"),
        ]),
        d("192.168.1.30", "F8:BC:12:34:2F:C2", "Dell", "desk-01", T.windows_pc, [
            p(3389, "ms-wbt-server", product="Microsoft Terminal Services"),
        ]),
        d("192.168.1.40", "F8:BC:12:31:B7:B0", "Dell", "srv-db", T.server, [
            p(22, "ssh", product="OpenSSH", version="8.4p1 Debian 5+deb11u3"),
            p(3306, "mysql", product="MySQL", version="8.0.36"),
        ]),
    ]),
    "V4_legacy.xml": (1793599131, "V4_legacy.xml", [
        d("192.168.1.1", "A0:40:A0:87:16:EB", "Netgear", "gateway", T.router, [
            p(23, "telnet", product="BusyBox telnetd"),
            p(80, "http", product="mini_httpd", version="1.19", title="Router Setup"),
            p(161, "snmp", protocol="udp", product="SNMPv1 server", extrainfo="public"),
        ]),
        d("192.168.1.60", "F8:BC:12:3F:C1:28", "Dell", "oldsrv", T.server, [
            p(21, "ftp", product="vsftpd", version="2.3.4"),
        ]),
        # MAC present but no vendor attribute, empty <hostnames>: UNKNOWN_DEVICE
        d("192.168.1.99", "02:1A:7D:96:B9:62", None, None, T.unknown, [
            p(8888, "sun-answerbook"),
        ]),
    ]),
    "V5_nonstandard_ports.xml": (1793612349, "V5_nonstandard_ports.xml", [
        d("192.168.1.5", "24:0A:C4:23:17:74", "Espressif", "plug-1", T.iot_device, [
            p(2323, "telnet", product="BusyBox telnetd"),
        ]),
        d("192.168.1.6", "3C:EF:8C:94:28:77", "Dahua", "nvr", T.camera, [
            p(8081, "http", product="nginx", title="Admin Panel"),
        ]),
        d("192.168.1.7", "B8:27:EB:33:C2:8E", "Raspberry Pi Foundation", "cache",
          T.single_board, [
            p(6380, "redis", product="Redis key-value store", version="7.2.4"),
        ]),
        d("192.168.1.8", "24:5A:4C:E8:BA:53", "Ubiquiti", "access-point", T.router, [
            p(8443, "http", product="nginx", tunnel="ssl", title="Admin Login"),
        ]),
        d("192.168.1.9", "F8:BC:12:BD:B5:6B", "Dell", "db-backup", T.server, [
            p(3306, "mysql", state="filtered"),
        ]),
    ]),
    "V6a_before.xml": (1793607841, "V6a_before.xml", [
        d("192.168.1.1", "50:C7:BF:88:24:57", "TP-Link", "router.lan", T.router, [
            p(80, "http", product="lighttpd", title="Router Login"),
            p(1900, "upnp", protocol="udp", product="MiniUPnP", version="2.1"),
        ]),
        d("192.168.1.20", "54:E1:AD:7D:53:EC", "Lenovo", "laptop-ioana", T.laptop, []),
        d("192.168.1.30", "24:0A:C4:C2:8A:70", "Espressif", "plug-kitchen", T.iot_device, [
            p(23, "telnet", product="BusyBox telnetd"),
        ]),
    ]),
    "V6b_after.xml": (1793609733, "V6b_after.xml", [
        d("192.168.1.1", "50:C7:BF:A6:1C:75", "TP-Link", "router.lan", T.router, [
            p(443, "http", product="lighttpd", tunnel="ssl", title="Router Login"),
        ]),
        d("192.168.1.20", "54:E1:AD:10:A1:CD", "Lenovo", "laptop-ioana", T.laptop, []),
        d("192.168.1.30", "24:0A:C4:89:21:6C", "Espressif", "plug-kitchen", T.iot_device, []),
    ]),
}

# file -> error (V7 is cut off mid-attribute inside the second host: nothing partial)
BROKEN = {
    "V7_broken.xml": "XML parse error: unclosed token: line 23, column 87",
}


def evidence(device: Device, port: Port | None, code: FindingCode) -> str:
    if port is None:  # UNKNOWN_DEVICE
        open_ports = ", ".join(
            f"{q.protocol}/{q.number} {q.service or '?'}" for q in device.ports if q.is_open
        )
        return f"no vendor, no hostname; open: {open_ports}"
    text = f"{port.protocol}/{port.number} {port.service}"
    banner = " ".join(x for x in (port.product, port.version) if x)
    if banner:
        text += f" ({banner})"
    if code is FindingCode.HTTP_ADMIN_CLEARTEXT:
        text += f' title "{port.scripts["http-title"]}"'
    if code is FindingCode.OUTDATED_SERVICE:
        text += " - on the outdated list"
    return text


def load_expected_findings() -> dict[str, list[dict[str, str]]]:
    rows: dict[str, list[dict[str, str]]] = {}
    with (VALIDATION / "expected_findings.csv").open(newline="") as fh:
        for row in csv.DictReader(fh):
            rows.setdefault(row["file"], []).append(row)
    return rows


def load_expected_scores() -> dict[str, str]:
    with (VALIDATION / "expected_scores.csv").open(newline="") as fh:
        return {row["file"]: row["network_score"] for row in csv.DictReader(fh)}


def build() -> dict[str, AnalysisResult]:
    expected = load_expected_findings()
    scores = load_expected_scores()
    results: dict[str, AnalysisResult] = {}

    for file, (start, arg_name, devices) in SCANS.items():
        by_ip = {dev.ip: dev for dev in devices}
        findings: list[Finding] = []
        for row in expected.get(file, []):
            code = FindingCode(row["finding_code"])
            entry = CATALOG[code]
            if row["severity"] != entry.severity.value:
                raise SystemExit(f"{file}: severity mismatch for {code}: {row['severity']}")
            dev = by_ip[row["ip"]]
            port = None
            if row["port"]:
                port = next(q for q in dev.ports if q.number == int(row["port"]) and q.is_open)
            findings.append(
                Finding(
                    file=file,
                    ip=dev.ip,
                    port=port.number if port else None,
                    code=code,
                    severity=entry.severity,
                    points=entry.points,
                    evidence=evidence(dev, port, code),
                    protocol=port.protocol if port else None,
                )
            )
        result = AnalysisResult(
            file=file,
            ok=True,
            devices=devices,
            findings=findings,
            score=score(findings),
            scan_started=datetime.fromtimestamp(start, UTC),
            nmap_args=ARGS.format(arg_name),
            analyzer_version=__version__,
        )
        if str(result.score) != scores[file]:
            raise SystemExit(f"{file}: score {result.score} != expected {scores[file]}")
        results[file] = result

    for file, error in BROKEN.items():
        if scores[file] != "ERROR":
            raise SystemExit(f"{file}: expected ERROR in expected_scores.csv")
        results[file] = AnalysisResult(
            file=file,
            ok=False,
            error=error,
            score=None,
            scan_started=None,
            nmap_args=None,
            analyzer_version=__version__,
        )

    missing = set(scores) - set(results)
    if missing:
        raise SystemExit(f"no mock for {sorted(missing)}")
    return results


def main() -> int:
    for file, result in build().items():
        out = MOCKS / f"{Path(file).stem}.json"
        out.write_text(result.model_dump_json(indent=2) + "\n", encoding="utf-8")
        print(f"wrote {out.relative_to(ROOT)}  score={result.score}  "
              f"findings={len(result.findings)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
