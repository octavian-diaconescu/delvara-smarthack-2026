"""Rule tests (E2): one positive and one negative case per catalog code, plus the traps."""

from __future__ import annotations

import pytest

from delvara.catalog import CATALOG, score
from delvara.engine.rules import apply_rules, outdated_rule, parse_version
from delvara.models import Device, FindingCode, Port

C = FindingCode


def port(service=None, number=1234, protocol="tcp", state="open", title=None, **fields) -> Port:
    scripts = {"http-title": title} if title is not None else {}
    return Port(
        number=number, protocol=protocol, state=state, service=service, scripts=scripts, **fields
    )


def device(*ports: Port, ip="10.0.0.2", vendor="Acme", hostname="box") -> Device:
    return Device(ip=ip, vendor=vendor, hostname=hostname, ports=list(ports))


def rows(*devices: Device) -> list[tuple[str, int | None, FindingCode]]:
    return [(f.ip, f.port, f.code) for f in apply_rules(list(devices), "f.xml")]


def codes(*ports: Port) -> list[FindingCode]:
    return [code for _, _, code in rows(device(*ports))]


@pytest.mark.parametrize(
    ("service", "code"),
    [
        ("telnet", C.TELNET_OPEN),
        ("ms-wbt-server", C.RDP_EXPOSED),
        ("vnc", C.VNC_EXPOSED),
        ("mysql", C.DB_EXPOSED),
        ("postgresql", C.DB_EXPOSED),
        ("redis", C.DB_EXPOSED),
        ("mongodb", C.DB_EXPOSED),
        ("rtsp", C.CAMERA_STREAM_EXPOSED),
        ("ftp", C.FTP_CLEARTEXT),
        ("mqtt", C.MQTT_EXPOSED),
        ("jetdirect", C.PRINTER_RAW_EXPOSED),
        ("ssh", C.SSH_OPEN),
    ],
)
def test_service_rule_uses_name_and_open_state_only(service, code):
    assert codes(port(service, number=40000)) == [code]
    for state in ("filtered", "closed", "open|filtered"):
        assert codes(port(service, state=state)) == []


@pytest.mark.parametrize(
    ("number", "service"), [(23, "http"), (3306, "unknown"), (21, None), (3389, "ipp")]
)
def test_port_number_alone_is_never_a_finding(number, service):
    assert codes(port(service, number=number)) == []


@pytest.mark.parametrize(("service", "code"), [("upnp", C.UPNP_EXPOSED), ("snmp", C.SNMP_EXPOSED)])
def test_udp_only_services(service, code):
    assert codes(port(service, protocol="udp")) == [code]
    assert codes(port(service, protocol="tcp")) == []
    assert codes(port(service, protocol="udp", state="open|filtered")) == []


@pytest.mark.parametrize(
    "title", ["Router Login", "ADMIN", "my configuration", "Setup", "ROUTER", "Settings page"]
)
def test_admin_title_words_match_any_case(title):
    assert codes(port("http", title=title)) == [C.HTTP_ADMIN_CLEARTEXT]


@pytest.mark.parametrize(
    "case",
    [
        {"service": "http", "title": "Welcome"},
        {"service": "http"},
        {"service": "http", "title": "Router Login", "tunnel": "ssl"},
        {"service": "https", "title": "Router Login"},
        {"service": "ssl/http", "title": "Router Login"},
        {"service": "http", "title": "Router Login", "state": "filtered"},
    ],
)
def test_no_http_admin_finding(case):
    assert codes(port(**case)) == []


def test_smb_is_one_finding_on_445_when_open():
    both = (port("netbios-ssn", number=139), port("microsoft-ds", number=445))
    assert rows(device(*both)) == [("10.0.0.2", 445, C.SMB_EXPOSED)]


def test_smb_falls_back_to_139_then_lowest_port():
    assert rows(device(port("netbios-ssn", number=139), port("microsoft-ds", number=5445))) == [
        ("10.0.0.2", 139, C.SMB_EXPOSED)
    ]
    assert rows(device(port("microsoft-ds", number=5445), port("netbios-ssn", number=1139))) == [
        ("10.0.0.2", 1139, C.SMB_EXPOSED)
    ]


def test_smb_ignores_filtered_445():
    ports = (port("microsoft-ds", number=445, state="filtered"), port("netbios-ssn", number=139))
    assert rows(device(*ports)) == [("10.0.0.2", 139, C.SMB_EXPOSED)]


def test_smb_is_per_device():
    first = device(port("microsoft-ds", number=445), ip="10.0.0.2")
    second = device(port("microsoft-ds", number=445), ip="10.0.0.3")
    assert len(rows(first, second)) == 2


def test_unknown_device_needs_no_vendor_no_hostname_and_an_open_port():
    open_port = port("sun-answerbook", number=8888)
    assert rows(device(open_port, vendor=None, hostname=None)) == [
        ("10.0.0.2", None, C.UNKNOWN_DEVICE)
    ]
    assert rows(device(port("x", protocol="udp"), vendor=None, hostname=None)) == [
        ("10.0.0.2", None, C.UNKNOWN_DEVICE)
    ]
    assert rows(device(open_port, vendor="Acme", hostname=None)) == []
    assert rows(device(open_port, vendor=None, hostname="box")) == []
    assert rows(device(vendor=None, hostname=None)) == []
    filtered = port("x", protocol="udp", state="open|filtered")
    assert rows(device(filtered, vendor=None, hostname=None)) == []


def test_unknown_device_row_sorts_after_the_devices_ports():
    ports = (port("telnet", number=23),)
    assert [p for _, p, _ in rows(device(*ports, vendor=None, hostname=None))] == [23, None]


def test_vsftpd_gives_two_rows_own_finding_first():
    ftp = port("ftp", number=21, product="vsftpd", version="2.3.4")
    assert codes(ftp) == [C.FTP_CLEARTEXT, C.OUTDATED_SERVICE]


def test_outdated_without_own_finding_is_still_reported():
    apache = port("http", number=80, product="Apache httpd", version="2.2.15")
    assert codes(apache) == [C.OUTDATED_SERVICE]


def test_outdated_ignores_ports_that_are_not_open():
    ftp = port("ftp", state="filtered", product="vsftpd", version="2.3.4")
    assert codes(ftp) == []


def test_ssh_with_outdated_version_scores_20():
    ssh = port("ssh", product="OpenSSH", version="7.2p2 Ubuntu 4ubuntu2.8")
    findings = apply_rules([device(ssh)], "f.xml")
    assert [f.code for f in findings] == [C.SSH_OPEN, C.OUTDATED_SERVICE]
    assert score(findings) == 80


@pytest.mark.parametrize(
    ("text", "parsed"),
    [
        ("7.2p2", (7, 2)),
        ("7.4", (7, 4)),
        ("8.9p1 Ubuntu", (8, 9)),
        ("8.4p1 Debian 5+deb11u3", (8, 4)),
        ("2.2.15", (2, 2, 15)),
        ("2.4.6", (2, 4, 6)),
        ("7.5", (7, 5)),
        ("10.0", (10, 0)),
        ("3.6.25", (3, 6, 25)),
        ("3.0.20-Debian", (3, 0, 20)),
        ("3.X", (3,)),
        ("3.X - 4.X", None),
        ("4.13", (4, 13)),
        ("unknown", None),
        ("", None),
        (None, None),
    ],
)
def test_parse_version(text, parsed):
    assert parse_version(text) == parsed


@pytest.mark.parametrize(
    ("product", "version", "outdated"),
    [
        ("vsftpd", "2.3.4", True),
        ("vsftpd", "2.3.5", False),
        ("vsftpd", "3.0.3", False),
        ("OpenSSH", "7.2p2", True),
        ("OpenSSH", "7.3", True),
        ("OpenSSH", "6.6.1p1 Ubuntu", True),
        ("OpenSSH", "7.4", False),
        ("OpenSSH", "8.9p1 Ubuntu", False),
        ("OpenSSH", "10.0", False),
        ("OpenSSH", "7", False),
        ("Apache httpd", "1.3.42", True),
        ("Apache httpd", "2.2.15", True),
        ("Apache httpd", "2.4.6", False),
        ("Apache httpd", "2", False),
        ("Apache Tomcat", "2.2.15", False),
        ("Microsoft IIS httpd", "7.5", True),
        ("Microsoft IIS httpd", "6.0", True),
        ("Microsoft IIS httpd", "8.5", False),
        ("Microsoft IIS httpd", "10.0", False),
        ("Samba smbd", "3.6.25", True),
        ("Samba smbd", "2.2.8", True),
        ("Samba smbd", "3.X", True),
        ("Samba smbd", "3.X - 4.X", False),
        ("Samba smbd", "4.13", False),
        ("Samba smbd", "4.15", False),
        ("OpenSSH", None, False),
        (None, "2.3.4", False),
    ],
)
def test_outdated_list(product, version, outdated):
    assert (outdated_rule(port("x", product=product, version=version)) is not None) is outdated


def test_findings_order_ip_numeric_then_port_with_none_last():
    far = device(port("telnet", number=23), ip="10.0.0.10")
    near = device(
        port("telnet", number=2323), port("snmp", number=161, protocol="udp"), ip="10.0.0.9"
    )
    assert [(ip, number) for ip, number, _ in rows(far, near)] == [
        ("10.0.0.9", 161),
        ("10.0.0.9", 2323),
        ("10.0.0.10", 23),
    ]


def test_finding_carries_catalog_severity_and_points():
    for finding in apply_rules([device(port("telnet"), port("ssh"))], "f.xml"):
        assert finding.severity == CATALOG[finding.code].severity
        assert finding.points == CATALOG[finding.code].points
        assert finding.file == "f.xml"


def test_evidence_is_capped():
    finding = apply_rules([device(port("http", title="login" + "x" * 500))], "f.xml")[0]
    assert len(finding.evidence) <= 200
