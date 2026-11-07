"""nmap XML parser (owner: engine).

Every validation file starts with ``<!DOCTYPE nmaprun>``: use defusedxml with
``forbid_dtd=False`` (default), ``forbid_entities=True``, ``forbid_external=True``.
Setting ``forbid_dtd=True`` turns every file into ERROR.
"""

from __future__ import annotations

from delvara.models import Device


class ScanParseError(Exception):
    """The file is not a usable nmap XML document (malformed, truncated, too large)."""


def parse_nmap_xml(data: bytes, file_name: str) -> list[Device]:
    """Parse nmap XML into devices with masked MACs. Raises ``ScanParseError``."""
    raise NotImplementedError("engine: parse_nmap_xml")
