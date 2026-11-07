"""Device labels: type + hostname, else type + brand + number; never an IP."""

from __future__ import annotations

from delvara.explain.labels import device_label, device_labels
from delvara.models import Device, DeviceType
from tests.unit.mock_data import MOCK_NAMES, load_mock


def test_named_devices_use_the_hostname():
    labels = device_labels(load_mock("V3_small_office").devices, "en")
    assert labels["192.168.1.10"] == "Printer (office-printer)"
    assert labels["192.168.1.30"] == "Windows computer (desk-01)"
    ro = device_labels(load_mock("V3_small_office").devices, "ro")
    assert ro["192.168.1.10"] == "Imprimantă (office-printer)"


def test_unnamed_devices_get_type_brand_and_number():
    devices = [
        Device(ip="192.168.1.40", vendor="Hikvision", device_type=DeviceType.camera),
        Device(ip="192.168.1.9", vendor="Hikvision", device_type=DeviceType.camera),
        Device(ip="192.168.1.50", vendor="Dahua", device_type=DeviceType.camera),
        Device(ip="192.168.1.99"),
    ]
    labels = device_labels(devices, "en")
    # numbered in IP order (.9 before .40), per type + brand
    assert labels["192.168.1.9"] == "Camera Hikvision #1"
    assert labels["192.168.1.40"] == "Camera Hikvision #2"
    assert labels["192.168.1.50"] == "Camera Dahua #1"
    assert labels["192.168.1.99"] == "Unknown device #1"
    assert device_label(devices[0], "ro", devices) == "Cameră Hikvision #2"


def test_labels_never_contain_an_ip():
    for name in MOCK_NAMES:
        result = load_mock(name)
        for lang in ("en", "ro"):
            for ip, label in device_labels(result.devices, lang).items():
                assert ip not in label
                assert not any(ch.isdigit() for ch in label.split("#")[0].split("(")[0])
