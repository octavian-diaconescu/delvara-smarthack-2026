"""Shared data models (contract, *frozen*).

Every track imports these. Changes only through a ``contract/*`` PR opened by the
senior with all three humans pinged (docs/plans/00-contract.md §4).

Finding identity (used by the history diff and by the validation harness) is
``(ip, port, code)``: two findings on the same port with different codes
(vsftpd 2.3.4 -> FTP_CLEARTEXT + OUTDATED_SERVICE) are two identities.
"""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field, field_validator

Lang = Literal["ro", "en"]
PortProtocol = Literal["tcp", "udp"]

EVIDENCE_MAX_CHARS = 200


class Severity(StrEnum):
    high = "high"
    medium = "medium"
    low = "low"
    info = "info"


class FindingCode(StrEnum):
    """Exactly the 15 catalog codes (brief pp. 8-10)."""

    TELNET_OPEN = "TELNET_OPEN"
    RDP_EXPOSED = "RDP_EXPOSED"
    VNC_EXPOSED = "VNC_EXPOSED"
    DB_EXPOSED = "DB_EXPOSED"
    CAMERA_STREAM_EXPOSED = "CAMERA_STREAM_EXPOSED"
    OUTDATED_SERVICE = "OUTDATED_SERVICE"
    FTP_CLEARTEXT = "FTP_CLEARTEXT"
    HTTP_ADMIN_CLEARTEXT = "HTTP_ADMIN_CLEARTEXT"
    SMB_EXPOSED = "SMB_EXPOSED"
    MQTT_EXPOSED = "MQTT_EXPOSED"
    UPNP_EXPOSED = "UPNP_EXPOSED"
    SNMP_EXPOSED = "SNMP_EXPOSED"
    PRINTER_RAW_EXPOSED = "PRINTER_RAW_EXPOSED"
    UNKNOWN_DEVICE = "UNKNOWN_DEVICE"
    SSH_OPEN = "SSH_OPEN"


class DeviceType(StrEnum):
    router = "router"
    camera = "camera"
    printer = "printer"
    nas = "nas"
    windows_pc = "windows_pc"
    laptop = "laptop"
    phone = "phone"
    smart_tv = "smart_tv"
    smart_hub = "smart_hub"
    iot_device = "iot_device"
    server = "server"
    single_board = "single_board"
    unknown = "unknown"


# --------------------------------------------------------------------------- scan data


class Port(BaseModel):
    number: int
    protocol: PortProtocol
    state: str  # raw nmap state, e.g. "open", "filtered", "open|filtered"
    service: str | None = None  # service@name
    product: str | None = None  # service@product
    version: str | None = None  # service@version
    tunnel: str | None = None  # service@tunnel ("ssl")
    extrainfo: str | None = None  # service@extrainfo
    scripts: dict[str, str] = Field(default_factory=dict)  # script@id -> @output

    @property
    def is_open(self) -> bool:
        """Only the exact nmap state ``open`` counts; ``open|filtered`` does not."""
        return self.state == "open"


class Device(BaseModel):
    ip: str
    mac_masked: str | None = None  # "AA:BB:CC:XX:XX:XX" - never the full MAC
    vendor: str | None = None  # only from address[@addrtype='mac']/@vendor
    hostname: str | None = None  # first hostname@name
    device_type: DeviceType = DeviceType.unknown
    ports: list[Port] = Field(default_factory=list)
    status: str = "up"


class Finding(BaseModel):
    file: str
    ip: str
    port: int | None  # None -> empty CSV column (UNKNOWN_DEVICE)
    code: FindingCode
    severity: Severity
    points: int
    evidence: str  # untrusted text (banners); truncated to EVIDENCE_MAX_CHARS
    protocol: PortProtocol | None = None

    @field_validator("evidence")
    @classmethod
    def _cap_evidence(cls, value: str) -> str:
        return value[:EVIDENCE_MAX_CHARS]


class AnalysisResult(BaseModel):
    file: str
    ok: bool
    error: str | None = None  # ok=False -> score None, CSV "ERROR"
    devices: list[Device] = Field(default_factory=list)
    findings: list[Finding] = Field(default_factory=list)
    score: int | None = None
    scan_started: datetime | None = None  # nmaprun@start, display only
    nmap_args: str | None = None  # nmaprun@args, display only
    analyzer_version: str


# --------------------------------------------------------------------------- explanations


class Reference(BaseModel):
    framework: Literal["CIS", "OWASP-IoT"]
    id: str
    title: str


class Explanation(BaseModel):
    code: FindingCode
    lang: Lang
    title: str
    summary: str  # <= 2 sentences
    steps: list[str] = Field(min_length=1, max_length=5)  # 1..5 ordered
    references: list[Reference] = Field(default_factory=list)
    source: Literal["template", "llm"] = "template"


class DeviceRisk(BaseModel):
    ip: str
    device_type: DeviceType
    risk_points: int
    findings: list[Finding]
    rank: int


class Priority(BaseModel):
    most_dangerous: DeviceRisk | None
    first_fix: Finding | None
    explanation: Explanation | None
    ranking: list[DeviceRisk]


# --------------------------------------------------------------------------- history


class PortRef(BaseModel):
    ip: str
    port: int
    protocol: PortProtocol
    service: str | None = None


class Alert(BaseModel):
    kind: Literal["new_device", "new_port"]
    ip: str
    port: int | None = None
    message_en: str
    message_ro: str


class ScanDiff(BaseModel):
    """Devices are identified by IP, never by MAC (V6a/V6b: same IPs, different MACs)."""

    prev_scan_id: int
    curr_scan_id: int
    new_devices: list[str]  # IPs
    removed_devices: list[str]  # IPs
    opened_ports: list[PortRef]
    closed_ports: list[PortRef]
    new_findings: list[Finding]
    resolved_findings: list[Finding]
    score_prev: int | None
    score_curr: int | None
    alerts: list[Alert]


class ScanRecord(BaseModel):
    """History row."""

    id: int
    file: str
    imported_at: datetime
    label: str | None
    result: AnalysisResult


# --------------------------------------------------------------------------- scanner / Q&A


class NetworkInfo(BaseModel):
    interface: str
    ip: str
    cidr: str
    gateway: str | None


class ScopeDecision(BaseModel):
    allowed: bool
    target: str
    allowlist: list[str]
    reason_en: str
    reason_ro: str


class Answer(BaseModel):
    text: str
    grounded: bool
    source: Literal["template", "llm", "rules"]
    evidence: list[str]
