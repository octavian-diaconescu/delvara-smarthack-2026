"""nmap XML parser (owner: engine).

Every validation file starts with ``<!DOCTYPE nmaprun>``: use defusedxml with
``forbid_dtd=False`` (default), ``forbid_entities=True``, ``forbid_external=True``.
Setting ``forbid_dtd=True`` turns every file into ERROR.

The input is passed as bytes so the XML declaration picks the encoding. Banner text is
untrusted: control characters are removed from everything kept from the file. The full
MAC address never leaves ``_mask_mac``.
"""

from __future__ import annotations

import ipaddress
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import get_args
from xml.etree.ElementTree import Element, ParseError

from defusedxml import DefusedXmlException
from defusedxml.ElementTree import fromstring

from delvara.models import Device, Port, PortProtocol

DEFAULT_MAX_BYTES = 50_000_000
SCRIPT_OUTPUT_MAX_CHARS = 500

_MAC_RE = re.compile(r"^[0-9A-Fa-f]{2}(?::[0-9A-Fa-f]{2}){5}$")
_WHITESPACE_CONTROLS = {ord(c): " " for c in "\t\n\r"}
_OTHER_CONTROLS = {
    code: None for code in (*range(0x00, 0x20), *range(0x7F, 0xA0)) if code not in (9, 10, 13)
}
_CONTROLS = _WHITESPACE_CONTROLS | _OTHER_CONTROLS
_PROTOCOLS = get_args(PortProtocol)


class ScanParseError(Exception):
    """The file is not a usable nmap XML document (malformed, truncated, too large)."""


@dataclass(frozen=True)
class ParsedScan:
    devices: list[Device]
    started: datetime | None
    nmap_args: str | None


def parse_nmap_xml(
    data: bytes, file_name: str, *, max_bytes: int = DEFAULT_MAX_BYTES
) -> list[Device]:
    """Parse nmap XML into devices with masked MACs. Raises ``ScanParseError``."""
    return parse_scan(data, file_name, max_bytes=max_bytes).devices


def parse_scan(data: bytes, file_name: str, *, max_bytes: int = DEFAULT_MAX_BYTES) -> ParsedScan:
    """Like ``parse_nmap_xml``, and also keeps the display-only ``nmaprun`` attributes."""
    root = _parse_root(data, file_name, max_bytes)
    devices = [
        device
        for host in root.findall("host")
        if (device := _parse_host(host, file_name)) is not None
    ]
    devices.sort(key=lambda d: int(ipaddress.IPv4Address(d.ip)))
    return ParsedScan(devices, _parse_start(root.get("start")), _clean(root.get("args")))


def _parse_root(data: bytes, file_name: str, max_bytes: int) -> Element:
    if len(data) > max_bytes:
        raise ScanParseError(f"{file_name}: file is larger than the {max_bytes} byte limit")
    try:
        root = fromstring(data, forbid_dtd=False, forbid_entities=True, forbid_external=True)
    except DefusedXmlException as exc:
        raise ScanParseError(f"{file_name}: XML entities are not allowed") from exc
    except ParseError as exc:
        raise ScanParseError(f"XML parse error: {file_name} is truncated or malformed") from exc
    except (ValueError, LookupError) as exc:  # bad or unsupported encoding declaration
        raise ScanParseError(f"XML parse error: {file_name} has a bad encoding") from exc
    if root.tag != "nmaprun":
        raise ScanParseError(f"{file_name}: not an nmap XML file")
    return root


def _parse_host(host: Element, file_name: str) -> Device | None:
    status = host.find("status")
    if status is None or status.get("state") != "up":
        return None

    ip = mac = vendor = None
    for address in host.findall("address"):
        kind = address.get("addrtype")
        if kind == "ipv4" and ip is None:
            ip = address.get("addr")
        elif kind == "mac" and mac is None:
            mac = address.get("addr")
            vendor = address.get("vendor")
    if ip is None:
        return None
    try:
        ipaddress.IPv4Address(ip)
    except ValueError as exc:
        raise ScanParseError(f"{file_name}: invalid host address") from exc

    ports = [
        port
        for element in host.findall("ports/port")
        if (port := _parse_port(element, file_name)) is not None
    ]
    ports.sort(key=lambda p: (p.protocol, p.number))
    return Device(
        ip=ip,
        mac_masked=_mask_mac(mac),
        vendor=_clean(vendor),
        hostname=_first_hostname(host),
        ports=ports,
        status="up",
    )


def _parse_port(element: Element, file_name: str) -> Port | None:
    protocol = element.get("protocol")
    if protocol not in _PROTOCOLS:  # sctp and ip scans: outside the model and the catalog
        return None
    try:
        number = int(element.get("portid", ""))
    except ValueError as exc:
        raise ScanParseError(f"{file_name}: invalid port number") from exc
    if not 0 <= number <= 65535:
        raise ScanParseError(f"{file_name}: invalid port number")

    state = element.find("state")
    service = element.find("service")
    attrs = service.attrib if service is not None else {}
    return Port(
        number=number,
        protocol=protocol,
        state=(state.get("state", "unknown") if state is not None else "unknown"),
        service=_clean(attrs.get("name")),
        product=_clean(attrs.get("product")),
        version=_clean(attrs.get("version")),
        tunnel=_clean(attrs.get("tunnel")),
        extrainfo=_clean(attrs.get("extrainfo")),
        scripts={
            script_id: (_clean(script.get("output")) or "")[:SCRIPT_OUTPUT_MAX_CHARS]
            for script in element.findall("script")
            if (script_id := _clean(script.get("id")))
        },
    )


def _first_hostname(host: Element) -> str | None:
    for hostname in host.findall("hostnames/hostname"):
        if name := _clean(hostname.get("name")):
            return name
    return None


def _mask_mac(mac: str | None) -> str | None:
    """``AA:BB:CC:DD:EE:FF`` -> ``AA:BB:CC:XX:XX:XX``; anything else is dropped, not kept."""
    if mac is None or not _MAC_RE.match(mac):
        return None
    return f"{mac[:8].upper()}:XX:XX:XX"


def _parse_start(value: str | None) -> datetime | None:
    try:
        return datetime.fromtimestamp(int(value or ""), tz=UTC)
    except (ValueError, OverflowError, OSError):
        return None


def _clean(value: str | None) -> str | None:
    """Remove control characters; tabs and line breaks become spaces. Empty -> ``None``."""
    if value is None:
        return None
    return value.translate(_CONTROLS).strip() or None
