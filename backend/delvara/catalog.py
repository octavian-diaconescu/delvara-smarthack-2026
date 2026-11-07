"""Finding catalog as code (contract, *frozen*) - copied from the brief, pp. 8-10.

Nothing here adds a rule, code, severity or point that is not in the brief.
The engine track turns these data into rules (``delvara.engine.rules``); this module
holds only the data, the outdated-version list and the score formula.

Code                   Sev     Pts  Report when (service name, state ``open`` only)
---------------------  ------  ---  ---------------------------------------------------------
TELNET_OPEN            high    20   service ``telnet``, any port
RDP_EXPOSED            high    20   service ``ms-wbt-server``
VNC_EXPOSED            high    20   service ``vnc``
DB_EXPOSED             high    20   service ``mysql``, ``postgresql``, ``redis`` or ``mongodb``
CAMERA_STREAM_EXPOSED  high    20   service ``rtsp``
OUTDATED_SERVICE       high    20   version on the outdated list (in addition to the service's
                                    own finding)
FTP_CLEARTEXT          medium  10   service ``ftp``
HTTP_ADMIN_CLEARTEXT   medium  10   service ``http`` without SSL, and page title contains one
                                    of ADMIN_TITLE_WORDS
SMB_EXPOSED            medium  10   service ``microsoft-ds`` or ``netbios-ssn``; one per device
                                    (port 445 if open, else 139)
MQTT_EXPOSED           medium  10   service ``mqtt``
UPNP_EXPOSED           medium  10   service ``upnp`` on UDP
SNMP_EXPOSED           medium  10   service ``snmp`` on UDP
PRINTER_RAW_EXPOSED    low     5    service ``jetdirect``
UNKNOWN_DEVICE         low     5    no MAC vendor and no hostname, at least one open port;
                                    port column empty
SSH_OPEN               info    0    service ``ssh``

Score per file: ``max(0, 100 - sum(points))``.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from delvara.models import Finding, FindingCode, Severity


@dataclass(frozen=True)
class CatalogEntry:
    severity: Severity
    points: int
    title_key: str  # i18n key for the short title, e.g. "finding.telnet_open.title"


def _entry(code: FindingCode, severity: Severity, points: int) -> CatalogEntry:
    return CatalogEntry(severity, points, f"finding.{code.value.lower()}.title")


CATALOG: dict[FindingCode, CatalogEntry] = {
    code: _entry(code, severity, points)
    for code, severity, points in (
        (FindingCode.TELNET_OPEN, Severity.high, 20),
        (FindingCode.RDP_EXPOSED, Severity.high, 20),
        (FindingCode.VNC_EXPOSED, Severity.high, 20),
        (FindingCode.DB_EXPOSED, Severity.high, 20),
        (FindingCode.CAMERA_STREAM_EXPOSED, Severity.high, 20),
        (FindingCode.OUTDATED_SERVICE, Severity.high, 20),
        (FindingCode.FTP_CLEARTEXT, Severity.medium, 10),
        (FindingCode.HTTP_ADMIN_CLEARTEXT, Severity.medium, 10),
        (FindingCode.SMB_EXPOSED, Severity.medium, 10),
        (FindingCode.MQTT_EXPOSED, Severity.medium, 10),
        (FindingCode.UPNP_EXPOSED, Severity.medium, 10),
        (FindingCode.SNMP_EXPOSED, Severity.medium, 10),
        (FindingCode.PRINTER_RAW_EXPOSED, Severity.low, 5),
        (FindingCode.UNKNOWN_DEVICE, Severity.low, 5),
        (FindingCode.SSH_OPEN, Severity.info, 0),
    )
}


@dataclass(frozen=True)
class OutdatedRule:
    """One line of the brief's outdated list.

    ``product_match`` is matched case-insensitively against the start of
    ``service@product``. Exactly one of ``exact`` / ``max_version`` is set:

    * ``exact``: the parsed version equals this tuple (vsftpd 2.3.4).
    * ``max_version``: the parsed version, truncated to ``len(max_version)``
      components, is ``<=`` this tuple (inclusive upper bound).

    Parsing the version string (``8.9p1``, ``8.4p1 Debian 5+deb11u3``, ``3.X - 4.X``)
    is the engine's job; only a definite parsed version may match (open question 5).
    """

    product_match: str
    label: str  # the brief's wording, for evidence/explanations
    exact: tuple[int, ...] | None = None
    max_version: tuple[int, ...] | None = None

    def __post_init__(self) -> None:
        if (self.exact is None) == (self.max_version is None):
            raise ValueError("OutdatedRule needs exactly one of exact / max_version")


OUTDATED: list[OutdatedRule] = [
    OutdatedRule("vsftpd", "vsftpd 2.3.4", exact=(2, 3, 4)),
    OutdatedRule("OpenSSH", "OpenSSH < 7.4", max_version=(7, 3)),
    OutdatedRule("Apache httpd", "Apache httpd 2.2.x or older", max_version=(2, 2)),
    OutdatedRule("Microsoft IIS", "Microsoft IIS 7.5 or older", max_version=(7, 5)),
    OutdatedRule("Samba", "Samba 3.x or older", max_version=(3,)),
]

# HTTP_ADMIN_CLEARTEXT: case-insensitive substring match on the http-title output
# (open question 3 default).
ADMIN_TITLE_WORDS: tuple[str, ...] = ("login", "admin", "config", "setup", "router", "settings")

DB_SERVICES: frozenset[str] = frozenset({"mysql", "postgresql", "redis", "mongodb"})

# SMB_EXPOSED: one finding per device, on 445 if open, else 139
# (else the lowest open SMB port - open question 6 default).
SMB_SERVICES: tuple[str, ...] = ("microsoft-ds", "netbios-ssn")

MAX_SCORE = 100


def score(findings: Iterable[Finding]) -> int:
    """``max(0, 100 - sum(points))`` over one file's findings, points from the catalog."""
    return max(0, MAX_SCORE - sum(CATALOG[f.code].points for f in findings))
