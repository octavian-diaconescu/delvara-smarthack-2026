"""Device-type guess (owner: explain). Contract stub: always ``unknown``."""

from __future__ import annotations

from delvara.models import Device, DeviceType


def guess_device_type(device: Device) -> DeviceType:
    return DeviceType.unknown
