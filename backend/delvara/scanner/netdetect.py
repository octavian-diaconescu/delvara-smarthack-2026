"""FR-01: detect the connected network."""

from __future__ import annotations

from delvara.models import NetworkInfo


def detect_network() -> NetworkInfo:
    raise NotImplementedError("engine: detect_network")
