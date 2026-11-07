"""Plan 02 X3: device-type guess (table test over the mocks, contract §9)."""

from __future__ import annotations

import pytest

from delvara.explain.device_type import guess_device_type
from delvara.models import Device, DeviceType, Port
from tests.unit.mock_data import MOCK_NAMES, load_mock


def _mock_devices():
    for name in MOCK_NAMES:
        for device in load_mock(name).devices:
            yield pytest.param(device, id=f"{name}-{device.ip}")


@pytest.mark.parametrize("device", list(_mock_devices()))
def test_guess_matches_contract_expectation(device):
    # The mocks carry the §9 expected type; the guess must not peek at it.
    expected = device.device_type
    blank = device.model_copy(update={"device_type": DeviceType.unknown})
    assert guess_device_type(blank) == expected


def test_contract_examples():
    v5 = {d.ip: d for d in load_mock("V5_nonstandard_ports").devices}
    v3 = {d.ip: d for d in load_mock("V3_small_office").devices}
    v4 = {d.ip: d for d in load_mock("V4_legacy").devices}
    assert guess_device_type(v5["192.168.1.8"]) is DeviceType.router  # Ubiquiti access-point
    assert guess_device_type(v3["192.168.1.20"]) is DeviceType.nas  # Synology nas
    assert guess_device_type(v4["192.168.1.99"]) is DeviceType.unknown  # nothing to go on


def test_service_and_vendor_are_checked_together_row_by_row():
    """V5 .7: Raspberry Pi + redis -> single_board (row before server), as in contract §9."""
    device = Device(
        ip="10.0.0.7",
        vendor="Raspberry Pi Foundation",
        hostname="cache",
        ports=[Port(number=6380, protocol="tcp", state="open", service="redis")],
    )
    assert guess_device_type(device) is DeviceType.single_board


def test_hostname_wins_over_vendor():
    device = Device(ip="10.0.0.2", vendor="TP-Link", hostname="garden-cam")
    assert guess_device_type(device) is DeviceType.camera


def test_only_open_ports_count():
    filtered = Port(number=3389, protocol="tcp", state="filtered", service="ms-wbt-server")
    assert guess_device_type(Device(ip="10.0.0.3", ports=[filtered])) is DeviceType.unknown
    opened = filtered.model_copy(update={"state": "open"})
    assert guess_device_type(Device(ip="10.0.0.3", ports=[opened])) is DeviceType.windows_pc


@pytest.mark.parametrize(
    ("vendor", "ports", "expected"),
    [
        ("Google", [8009], DeviceType.smart_tv),
        ("Google", [], DeviceType.unknown),  # a Google phone with nothing open is not a TV
        ("Apple", [], DeviceType.laptop),
        ("Apple", [5000], DeviceType.unknown),
        ("HP Inc", [], DeviceType.printer),
        ("Shpx Ltd", [], DeviceType.unknown),  # "hp" only as a whole word
    ],
)
def test_vendor_conditions(vendor, ports, expected):
    device = Device(
        ip="10.0.0.9",
        vendor=vendor,
        ports=[Port(number=n, protocol="tcp", state="open", service="x") for n in ports],
    )
    assert guess_device_type(device) is expected


def test_never_raises_and_is_pure():
    weird = Device.model_construct(ip="x", hostname=None, vendor=None, ports=None)
    assert guess_device_type(weird) is DeviceType.unknown
    device = load_mock("V3_small_office").devices[0]
    before = device.model_dump()
    assert guess_device_type(device) == guess_device_type(device)
    assert device.model_dump() == before
