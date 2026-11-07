"""How a device is named in everything the user reads (explanations, answers, report).

Decided by the pair: the user never sees an IP or MAC address. A device is shown as its
type plus its hostname ("Printer (office-printer)"). A device without a hostname is
shown as type + brand + number ("Camera Hikvision #2"), numbered within the same type and
brand in IP order, so two identical cameras can still be told apart.

Hostnames stay on this machine: these labels are for the local UI and report only and
are never sent to the LLM (NFR-02; see ``delvara.explain.service``).
"""

from __future__ import annotations

import ipaddress
from collections.abc import Iterable

from delvara.explain.device_type import guess_device_type
from delvara.explain.templates import device_type_label, generic
from delvara.models import Device, DeviceType, Lang


def device_type_of(device: Device) -> DeviceType:
    """The engine's type when it set one, else our own guess."""
    if device.device_type is not DeviceType.unknown:
        return device.device_type
    return guess_device_type(device)


def ip_sort_key(ip: str) -> tuple[int, int | str]:
    try:
        return (0, int(ipaddress.ip_address(ip)))
    except ValueError:
        return (1, ip)


def device_labels(devices: Iterable[Device], lang: Lang) -> dict[str, str]:
    """IP -> label for every device of one scan (the IP is only the lookup key)."""
    ordered = sorted(devices, key=lambda d: ip_sort_key(d.ip))
    counters: dict[tuple[DeviceType, str], int] = {}
    labels: dict[str, str] = {}
    for device in ordered:
        kind = device_type_of(device)
        type_label = device_type_label(kind, lang)
        if device.hostname:
            labels[device.ip] = generic("label_named", lang, type=type_label, name=device.hostname)
            continue
        vendor = (device.vendor or "").strip()
        counters[(kind, vendor)] = n = counters.get((kind, vendor), 0) + 1
        key = "label_numbered" if vendor else "label_numbered_no_vendor"
        labels[device.ip] = generic(key, lang, type=type_label, vendor=vendor, n=n)
    return labels


def device_label(device: Device, lang: Lang, devices: Iterable[Device] | None = None) -> str:
    """Label of one device; pass the scan's ``devices`` so the number is right."""
    pool = list(devices) if devices is not None else [device]
    if not any(d.ip == device.ip for d in pool):
        pool.append(device)
    return device_labels(pool, lang)[device.ip]
