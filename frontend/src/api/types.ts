// Hand-copied from backend/delvara/models.py and the response classes in
// backend/delvara/api/routes.py. Keep in sync through contract PRs only.

export type Lang = 'ro' | 'en'
export type PortProtocol = 'tcp' | 'udp'

export type Severity = 'high' | 'medium' | 'low' | 'info'

export type FindingCode =
  | 'TELNET_OPEN'
  | 'RDP_EXPOSED'
  | 'VNC_EXPOSED'
  | 'DB_EXPOSED'
  | 'CAMERA_STREAM_EXPOSED'
  | 'OUTDATED_SERVICE'
  | 'FTP_CLEARTEXT'
  | 'HTTP_ADMIN_CLEARTEXT'
  | 'SMB_EXPOSED'
  | 'MQTT_EXPOSED'
  | 'UPNP_EXPOSED'
  | 'SNMP_EXPOSED'
  | 'PRINTER_RAW_EXPOSED'
  | 'UNKNOWN_DEVICE'
  | 'SSH_OPEN'

export type DeviceType =
  | 'router'
  | 'camera'
  | 'printer'
  | 'nas'
  | 'windows_pc'
  | 'laptop'
  | 'phone'
  | 'smart_tv'
  | 'smart_hub'
  | 'iot_device'
  | 'server'
  | 'single_board'
  | 'unknown'

export interface Port {
  number: number
  protocol: PortProtocol
  /** Raw nmap state: "open", "filtered", "open|filtered"... Only "open" counts as open. */
  state: string
  service: string | null
  product: string | null
  version: string | null
  tunnel: string | null
  extrainfo: string | null
  scripts: Record<string, string>
}

export interface Device {
  ip: string
  /** "AA:BB:CC:XX:XX:XX": never the full MAC. */
  mac_masked: string | null
  vendor: string | null
  hostname: string | null
  device_type: DeviceType
  ports: Port[]
  status: string
}

export interface Finding {
  file: string
  ip: string
  port: number | null
  code: FindingCode
  severity: Severity
  points: number
  /** Untrusted text (banners): render as text only. */
  evidence: string
  protocol: PortProtocol | null
}

export interface AnalysisResult {
  file: string
  ok: boolean
  error: string | null
  devices: Device[]
  findings: Finding[]
  score: number | null
  scan_started: string | null
  nmap_args: string | null
  analyzer_version: string
}

export interface Reference {
  framework: 'CIS' | 'OWASP-IoT'
  id: string
  title: string
}

export interface Explanation {
  code: FindingCode
  lang: Lang
  title: string
  summary: string
  steps: string[]
  references: Reference[]
  source: 'template' | 'llm'
}

export interface DeviceRisk {
  ip: string
  device_type: DeviceType
  risk_points: number
  findings: Finding[]
  rank: number
}

export interface Priority {
  most_dangerous: DeviceRisk | null
  first_fix: Finding | null
  explanation: Explanation | null
  ranking: DeviceRisk[]
}

export interface PortRef {
  ip: string
  port: number
  protocol: PortProtocol
  service: string | null
}

export interface Alert {
  kind: 'new_device' | 'new_port'
  ip: string
  port: number | null
  message_en: string
  message_ro: string
}

export interface ScanDiff {
  prev_scan_id: number
  curr_scan_id: number
  new_devices: string[]
  removed_devices: string[]
  opened_ports: PortRef[]
  closed_ports: PortRef[]
  new_findings: Finding[]
  resolved_findings: Finding[]
  score_prev: number | null
  score_curr: number | null
  alerts: Alert[]
}

/** History row (ScanRecordView in routes.py: ScanRecord + bilingual error for failed analyses). */
export interface ScanRecord {
  id: number
  file: string
  imported_at: string
  label: string | null
  result: AnalysisResult
  error_en?: string | null
  error_ro?: string | null
}

export interface ScanSummary {
  id: number
  file: string
  imported_at: string
  label: string | null
  ok: boolean
  score: number | null
  device_count: number
  finding_count: number
}

export interface FindingView {
  finding: Finding
  device: Device | null
  explanation: Explanation
}

export interface Answer {
  text: string
  grounded: boolean
  source: 'template' | 'llm' | 'rules'
  evidence: string[]
}

export interface Config {
  llm_enabled: boolean
  llm_provider: string
  languages: string[]
  max_upload_bytes: number
}

export interface Health {
  status: string
  version: string
}

export interface InboxFile {
  name: string
  size: number
  modified: string
}

export interface NetworkInfo {
  interface: string
  ip: string
  cidr: string
  gateway: string | null
}

export interface ScopeCheck {
  allowed: boolean
  target: string
  allowlist: string[]
  reason_en: string
  reason_ro: string
  network: NetworkInfo | null
}

export interface Deleted {
  deleted: number
  inbox_files_deleted: number
}

export interface ApiErrorBody {
  error: { code: string; message_en: string; message_ro: string }
}
