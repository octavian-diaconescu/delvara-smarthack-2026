"""Parser tests (E1): hand-written cases plus the seven released validation files."""

from __future__ import annotations

import re
from datetime import UTC, datetime
from pathlib import Path

import pytest

from delvara.engine import analyze_file
from delvara.engine.parser import (
    SCRIPT_OUTPUT_MAX_CHARS,
    ScanParseError,
    parse_nmap_xml,
    parse_scan,
)

ROOT = Path(__file__).resolve().parents[4]
FIXTURES = ROOT / "backend" / "tests" / "fixtures" / "engine"
VALIDATION = ROOT / "tests" / "fixtures" / "validation" / "public_validation_set"
FULL_MAC = re.compile(r"(?:[0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}")


def parse_fixture(name: str):
    return parse_nmap_xml((FIXTURES / name).read_bytes(), name)


def wrap(hosts: str) -> bytes:
    return f'<?xml version="1.0"?><!DOCTYPE nmaprun><nmaprun>{hosts}</nmaprun>'.encode()


def host(ip: str = "10.0.0.2", ports: str = "", state: str = "up") -> str:
    return (
        f'<host><status state="{state}"/><address addr="{ip}" addrtype="ipv4"/>'
        f"<ports>{ports}</ports></host>"
    )


def test_ssl_tunnel_is_kept():
    port = parse_fixture("ssl_tunnel.xml")[0].ports[0]
    assert (port.service, port.tunnel, port.is_open) == ("http", "ssl", True)
    assert port.scripts == {"http-title": "Router Login"}


def test_filtered_is_not_open():
    port = parse_fixture("filtered.xml")[0].ports[0]
    assert port.state == "filtered"
    assert not port.is_open


def test_udp_open_filtered_is_not_open():
    port = parse_fixture("udp_open_filtered.xml")[0].ports[0]
    assert (port.protocol, port.state) == ("udp", "open|filtered")
    assert not port.is_open


def test_no_vendor_no_hostname_keeps_masked_mac():
    device = parse_fixture("no_vendor_no_hostname.xml")[0]
    assert device.vendor is None
    assert device.hostname is None
    assert device.mac_masked == "02:1A:7D:XX:XX:XX"


def test_product_and_version_are_kept():
    port = parse_fixture("two_services_same_port.xml")[0].ports[0]
    assert (port.service, port.product, port.version) == ("ftp", "vsftpd", "2.3.4")


def test_entity_injection_is_refused_without_reading_the_file():
    with pytest.raises(ScanParseError) as caught:
        parse_fixture("entity_injection.xml")
    assert "root:" not in str(caught.value)
    assert not analyze_file(FIXTURES / "entity_injection.xml").ok


def test_truncated_file_is_refused():
    with pytest.raises(ScanParseError):
        parse_fixture("truncated.xml")


def test_file_over_the_cap_is_refused(tmp_path):
    big = tmp_path / "big.xml"
    with big.open("wb") as fh:
        fh.write(wrap(host()))
        fh.truncate(60_000_000)  # sparse: generated here, never committed
    result = analyze_file(big)
    assert not result.ok
    assert "limit" in result.error


@pytest.mark.parametrize(
    "data",
    [
        b"",
        b"not xml",
        b"<html></html>",
        b'<?xml version="1.0" encoding="no-such-encoding"?><nmaprun/>',
    ],
)
def test_unusable_input_is_refused(data):
    with pytest.raises(ScanParseError):
        parse_nmap_xml(data, "x.xml")


@pytest.mark.parametrize("portid", ["abc", "", "-1", "70000"])
def test_bad_port_number_is_refused(portid):
    port = f'<port protocol="tcp" portid="{portid}"><state state="open"/></port>'
    with pytest.raises(ScanParseError):
        parse_nmap_xml(wrap(host(ports=port)), "x.xml")


def test_bad_ip_is_refused():
    with pytest.raises(ScanParseError):
        parse_nmap_xml(wrap(host(ip="10.0.0.x")), "x.xml")


def test_down_hosts_are_skipped():
    assert parse_nmap_xml(wrap(host(state="down")), "x.xml") == []


def test_devices_sort_numerically_and_ports_by_protocol_then_number():
    ports = "".join(
        f'<port protocol="{proto}" portid="{number}"><state state="open"/></port>'
        for proto, number in (("udp", 53), ("tcp", 443), ("tcp", 80))
    )
    devices = parse_nmap_xml(wrap(host("10.0.0.10", ports) + host("10.0.0.9")), "x.xml")
    assert [d.ip for d in devices] == ["10.0.0.9", "10.0.0.10"]
    assert [(p.protocol, p.number) for p in devices[1].ports] == [
        ("tcp", 80),
        ("tcp", 443),
        ("udp", 53),
    ]


def test_ports_outside_the_model_are_skipped():
    port = '<port protocol="sctp" portid="80"><state state="open"/></port>'
    assert parse_nmap_xml(wrap(host(ports=port)), "x.xml")[0].ports == []


def test_script_output_is_cleaned_and_truncated():
    output = "Login&#10;page" + "x" * 600 + "&#x7f;"
    port = (
        '<port protocol="tcp" portid="80"><state state="open"/>'
        f'<script id="http-title" output="{output}"/></port>'
    )
    title = parse_nmap_xml(wrap(host(ports=port)), "x.xml")[0].ports[0].scripts["http-title"]
    assert title.startswith("Login page")
    assert len(title) == SCRIPT_OUTPUT_MAX_CHARS


def test_malformed_mac_is_dropped_not_kept():
    data = wrap(
        '<host><status state="up"/><address addr="10.0.0.2" addrtype="ipv4"/>'
        '<address addr="AABBCCDDEEFF" addrtype="mac"/></host>'
    )
    assert parse_nmap_xml(data, "x.xml")[0].mac_masked is None


def test_non_ascii_encoding_comes_from_the_xml_declaration():
    data = (
        '<?xml version="1.0" encoding="ISO-8859-1"?><nmaprun><host><status state="up"/>'
        '<address addr="10.0.0.2" addrtype="ipv4"/>'
        '<hostnames><hostname name="café"/></hostnames></host></nmaprun>'
    ).encode("latin-1")
    assert parse_nmap_xml(data, "x.xml")[0].hostname == "café"


def test_scan_metadata_is_kept():
    scan = parse_scan((FIXTURES / "filtered.xml").read_bytes(), "filtered.xml")
    assert scan.started == datetime.fromtimestamp(1793599131, tz=UTC)
    assert scan.nmap_args == "nmap -sV -oX case.xml 10.0.0.0/28"


@pytest.mark.parametrize(
    ("name", "devices", "ports"),
    [
        ("V1_home_basic.xml", 3, 3),
        ("V2_smart_home.xml", 4, 7),
        ("V3_small_office.xml", 4, 8),
        ("V4_legacy.xml", 3, 5),
        ("V5_nonstandard_ports.xml", 5, 5),
        ("V6a_before.xml", 3, 3),
        ("V6b_after.xml", 3, 1),
    ],
)
def test_validation_files_parse_with_contract_counts(name, devices, ports):
    result = analyze_file(VALIDATION / name)
    assert result.ok, result.error
    assert len(result.devices) == devices
    assert sum(len(d.ports) for d in result.devices) == ports
    assert not FULL_MAC.search(result.model_dump_json())
    assert all(d.mac_masked.endswith(":XX:XX:XX") for d in result.devices)


def test_v7_is_an_error_with_nothing_partial():
    result = analyze_file(VALIDATION / "V7_broken.xml")
    assert not result.ok
    assert result.error.startswith("XML parse error")
    assert result.devices == []
    assert result.score is None


def test_missing_file_is_an_error_not_an_exception(tmp_path):
    assert not analyze_file(tmp_path / "missing.xml").ok
