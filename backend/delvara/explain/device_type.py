"""FR-03: guess what kind of device this is from its hostname, open services and vendor.

A deterministic first-match table (plan 02, X3). One row per device type, in the plan's
order. Matching runs in two passes:

1. **Hostname words**, row by row. A word the owner gave the device ("printer", "nas",
   "laptop-ana") is the strongest signal, so it wins over everything else.
2. **Open services and vendor**, row by row. Within a row either one is enough.

Why not three passes (hostname, then services, then vendor)? The contract's expected type
for V5 ``.7`` (Raspberry Pi, hostname ``cache``, open ``redis``) is ``single_board``. A
separate services pass would match ``redis`` -> ``server`` first. Checking service and
vendor together, row by row in the plan's order, gives ``single_board`` because that row
comes before ``server``. Every §9 expectation holds with this order (see the tests).

Pure: no I/O, never raises, the same device always gives the same answer.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, field

from delvara.models import Device, DeviceType


@dataclass(frozen=True)
class _Row:
    device_type: DeviceType
    hostname_words: tuple[str, ...] = ()
    services: frozenset[str] = frozenset()
    vendors: tuple[str, ...] = ()
    # Extra condition for the vendor match only (e.g. "with 8008/8009 open").
    vendor_needs: Callable[[Device], bool] | None = field(default=None, compare=False)


def _open_ports(device: Device) -> list:
    return [p for p in device.ports if p.is_open]


def _cast_ports_open(device: Device) -> bool:
    return any(p.number in (8008, 8009) for p in _open_ports(device))


def _no_open_ports(device: Device) -> bool:
    return not _open_ports(device)


TABLE: tuple[_Row, ...] = (
    _Row(
        DeviceType.router,
        hostname_words=("router", "gateway", "access-point"),
        vendors=("tp-link", "netgear", "ubiquiti", "asus", "huawei", "mikrotik"),
    ),
    _Row(
        DeviceType.camera,
        hostname_words=("cam", "ipcam", "nvr"),
        services=frozenset({"rtsp"}),
        vendors=("hikvision", "dahua", "reolink", "axis"),
    ),
    _Row(
        DeviceType.printer,
        hostname_words=("printer",),
        services=frozenset({"jetdirect", "ipp"}),
        vendors=("hp", "hewlett packard", "brother", "canon", "epson"),
    ),
    _Row(DeviceType.nas, hostname_words=("nas",), vendors=("synology", "qnap")),
    _Row(
        DeviceType.windows_pc,
        hostname_words=("desk", "pc", "desktop-"),
        services=frozenset({"ms-wbt-server", "microsoft-ds"}),
    ),
    _Row(DeviceType.smart_hub, hostname_words=("hub",), services=frozenset({"mqtt"})),
    _Row(
        DeviceType.smart_tv,
        hostname_words=("tv", "chromecast"),
        vendors=("google", "samsung", "lg"),
        vendor_needs=_cast_ports_open,
    ),
    _Row(
        DeviceType.iot_device,
        hostname_words=("plug", "bulb", "sensor"),
        vendors=("espressif", "tuya", "shelly"),
    ),
    _Row(DeviceType.single_board, vendors=("raspberry pi",)),
    _Row(
        DeviceType.server,
        hostname_words=("srv", "server", "db"),
        services=frozenset({"mysql", "postgresql", "redis"}),
    ),
    _Row(
        DeviceType.laptop,
        hostname_words=("laptop", "macbook", "thinkpad"),
        vendors=("dell", "lenovo", "apple"),
        vendor_needs=_no_open_ports,
    ),
    _Row(DeviceType.phone, hostname_words=("galaxy", "iphone", "pixel", "phone")),
)


def _vendor_matches(vendor: str, names: tuple[str, ...]) -> bool:
    """Whole-word match, so "hp" matches "HP Inc" but not a vendor that merely contains hp."""
    lowered = vendor.lower()
    return any(re.search(rf"(?<![\w-]){re.escape(n)}(?![\w-])", lowered) for n in names)


def _guess(device: Device) -> DeviceType:
    hostname = (device.hostname or "").lower()
    if hostname:
        for row in TABLE:
            if any(word in hostname for word in row.hostname_words):
                return row.device_type

    services = {p.service.lower() for p in _open_ports(device) if p.service}
    vendor = device.vendor or ""
    for row in TABLE:
        if services & row.services:
            return row.device_type
        if vendor and row.vendors and _vendor_matches(vendor, row.vendors):
            if row.vendor_needs is None or row.vendor_needs(device):
                return row.device_type
    return DeviceType.unknown


def guess_device_type(device: Device) -> DeviceType:
    try:
        return _guess(device)
    except Exception:  # noqa: BLE001 - contract: never raises (engine calls this per host)
        return DeviceType.unknown
