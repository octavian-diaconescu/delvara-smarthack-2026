import { ApiError, assertUploadSize, type ApiClient } from './client'
import type {
  Alert,
  AnalysisResult,
  Answer,
  Device,
  DeviceRisk,
  Explanation,
  Finding,
  FindingCode,
  FindingView,
  Lang,
  PortRef,
  Priority,
  ScanDiff,
  ScanRecord,
  ScanSummary,
  ScopeCheck,
} from './types'

// `@mocks` is a Vite alias (see vite.config.ts). When the folder is absent the glob is empty.
const modules = import.meta.glob<AnalysisResult>('@mocks/*.json', {
  eager: true,
  import: 'default',
})

const MAX_UPLOAD_BYTES = 10 * 1024 * 1024
const ALLOWED_NET = '192.168.1.0/24'

/** Mock results in file-name order: V1..V5, V6a, V6b, V7 -> ids 1..8. */
export function loadMockResults(): AnalysisResult[] {
  return Object.keys(modules)
    .sort()
    .map((key) => modules[key])
}

function humanise(code: string): string {
  const s = code.toLowerCase().replace(/_/g, ' ')
  return s.charAt(0).toUpperCase() + s.slice(1)
}

function placeholderExplanation(code: FindingCode, lang: Lang): Explanation {
  const title = humanise(code)
  return {
    code,
    lang,
    title,
    summary:
      lang === 'ro'
        ? `${title}. Explicație provizorie din datele demo.`
        : `${title}. Placeholder explanation from demo data.`,
    steps: [
      lang === 'ro'
        ? 'Pas provizoriu: verifică acest dispozitiv și oprește serviciul expus.'
        : 'Placeholder step: review this device and close the exposed service.',
    ],
    references: [],
    source: 'template',
  }
}

const byRisk = (a: Finding, b: Finding) =>
  b.points - a.points || a.ip.localeCompare(b.ip, undefined, { numeric: true }) || (a.port ?? 0) - (b.port ?? 0)

const openPorts = (devices: Device[]): PortRef[] =>
  devices.flatMap((d) =>
    d.ports
      .filter((p) => p.state === 'open')
      .map((p) => ({ ip: d.ip, port: p.number, protocol: p.protocol, service: p.service })),
  )

const portKey = (p: PortRef) => `${p.ip}|${p.protocol}|${p.port}`
const findingKey = (f: Finding) => `${f.ip}|${f.port ?? ''}|${f.code}`

function computeDiff(prev: ScanRecord, curr: ScanRecord): ScanDiff {
  const a = prev.result
  const b = curr.result
  const prevIps = new Set(a.devices.map((d) => d.ip))
  const currIps = new Set(b.devices.map((d) => d.ip))
  const prevPorts = openPorts(a.devices)
  const currPorts = openPorts(b.devices)
  const prevPortKeys = new Set(prevPorts.map(portKey))
  const currPortKeys = new Set(currPorts.map(portKey))
  const prevFindings = new Set(a.findings.map(findingKey))
  const currFindings = new Set(b.findings.map(findingKey))

  const newDevices = [...currIps].filter((ip) => !prevIps.has(ip))
  const openedPorts = currPorts.filter((p) => !prevPortKeys.has(portKey(p)))
  const alerts: Alert[] = [
    ...newDevices.map<Alert>((ip) => ({
      kind: 'new_device',
      ip,
      port: null,
      message_en: `New device on the network: ${ip}.`,
      message_ro: `Dispozitiv nou în rețea: ${ip}.`,
    })),
    ...openedPorts
      .filter((p) => prevIps.has(p.ip))
      .map<Alert>((p) => ({
        kind: 'new_port',
        ip: p.ip,
        port: p.port,
        message_en: `A new port is open on ${p.ip}: ${p.port}/${p.protocol}.`,
        message_ro: `Un port nou este deschis pe ${p.ip}: ${p.port}/${p.protocol}.`,
      })),
  ]
  return {
    prev_scan_id: prev.id,
    curr_scan_id: curr.id,
    new_devices: newDevices,
    removed_devices: [...prevIps].filter((ip) => !currIps.has(ip)),
    opened_ports: openedPorts,
    closed_ports: prevPorts.filter((p) => !currPortKeys.has(portKey(p))),
    new_findings: b.findings.filter((f) => !prevFindings.has(findingKey(f))),
    resolved_findings: a.findings.filter((f) => !currFindings.has(findingKey(f))),
    score_prev: a.score,
    score_curr: b.score,
    alerts,
  }
}

function withError(record: ScanRecord): ScanRecord {
  if (record.result.ok) return record
  const detail = record.result.error ? ` (${record.result.error})` : ''
  return {
    ...record,
    error_en: `The file ${record.file} could not be analysed: it is not a complete, valid nmap XML file${detail}.`,
    error_ro: `Fișierul ${record.file} nu a putut fi analizat: nu este un fișier nmap XML complet și valid${detail}.`,
  }
}

function ipv4ToInt(ip: string): number | null {
  const m = /^(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})$/.exec(ip)
  if (!m) return null
  const parts = m.slice(1).map(Number)
  if (parts.some((n) => n > 255)) return null
  return ((parts[0] << 24) | (parts[1] << 16) | (parts[2] << 8) | parts[3]) >>> 0
}

function inAllowedNet(target: string): boolean {
  const [ip, bits, ...rest] = target.trim().split('/')
  if (rest.length > 0) return false
  const n = ipv4ToInt(ip)
  const base = ipv4ToInt('192.168.1.0')
  if (n === null || base === null) return false
  if (bits !== undefined && !(/^\d{1,2}$/.test(bits) && Number(bits) >= 24 && Number(bits) <= 32)) return false
  return ((n ^ base) & 0xffffff00) === 0
}

/** Fresh, independent in-memory client (tests create one per case). */
export function createMockClient(): ApiClient & { __reset: () => void; __inject: (r: AnalysisResult) => number } {
  const now = () => new Date().toISOString()
  const initial = (): ScanRecord[] =>
    loadMockResults().map((result, i) => ({
      id: i + 1,
      file: result.file,
      imported_at: result.scan_started ?? '2026-11-02T00:00:00Z',
      label: null,
      result: structuredClone(result),
    }))
  let records: ScanRecord[] = initial()
  let nextId = records.length + 1

  const find = (id: number): ScanRecord => {
    const r = records.find((x) => x.id === id)
    if (!r) {
      throw new ApiError(404, 'not_found', `Scan ${id} was not found.`, `Scanarea ${id} nu a fost găsită.`)
    }
    return r
  }

  const sortedFindings = (r: ScanRecord) => [...r.result.findings].sort(byRisk)

  const client: ApiClient & { __reset: () => void; __inject: (r: AnalysisResult) => number } = {
    __reset() {
      records = initial()
      nextId = records.length + 1
    },
    __inject(result) {
      const record: ScanRecord = {
        id: nextId++,
        file: result.file,
        imported_at: result.scan_started ?? now(),
        label: null,
        result: structuredClone(result),
      }
      records = [...records, record]
      return record.id
    },
    isMock: true,
    supportsReport: false,
    health: async () => ({ status: 'ok', version: 'mock' }),
    config: async () => ({
      llm_enabled: false,
      llm_provider: 'none',
      languages: ['ro', 'en'],
      max_upload_bytes: MAX_UPLOAD_BYTES,
    }),
    async listScans() {
      return [...records]
        .sort((a, b) => b.id - a.id)
        .map<ScanSummary>((r) => ({
          id: r.id,
          file: r.file,
          imported_at: r.imported_at,
          label: r.label,
          ok: r.result.ok,
          score: r.result.score,
          device_count: r.result.devices.length,
          finding_count: r.result.findings.length,
        }))
    },
    async getScan(id) {
      return structuredClone(withError(find(id)))
    },
    async uploadScan(file, label) {
      assertUploadSize(file, MAX_UPLOAD_BYTES)
      const all = loadMockResults()
      const match = all.find((r) => r.file === file.name) ?? all.find((r) => r.file.startsWith('V1'))
      if (!match) {
        throw new ApiError(400, 'no_mocks', 'No demo data is available.', 'Nu există date demo disponibile.')
      }
      const record: ScanRecord = {
        id: nextId++,
        file: file.name,
        imported_at: now(),
        label: label ?? null,
        result: { ...structuredClone(match), file: file.name },
      }
      records = [...records, record]
      return structuredClone(withError(record))
    },
    async findings(id, lang) {
      const r = find(id)
      const devices = new Map(r.result.devices.map((d) => [d.ip, d]))
      return sortedFindings(r).map<FindingView>((finding) => ({
        finding,
        device: devices.get(finding.ip) ?? null,
        explanation: placeholderExplanation(finding.code, lang),
      }))
    },
    async priority(id, lang) {
      const r = find(id)
      const devices = new Map(r.result.devices.map((d) => [d.ip, d]))
      const groups = new Map<string, Finding[]>()
      for (const f of r.result.findings) groups.set(f.ip, [...(groups.get(f.ip) ?? []), f])
      const ranking = [...groups.entries()]
        .map(([ip, findings]) => ({
          ip,
          device_type: devices.get(ip)?.device_type ?? 'unknown',
          risk_points: findings.reduce((s, f) => s + f.points, 0),
          findings: [...findings].sort(byRisk),
        }))
        .sort(
          (a, b) => b.risk_points - a.risk_points || a.ip.localeCompare(b.ip, undefined, { numeric: true }),
        )
        .map<DeviceRisk>((d, i) => ({ ...d, rank: i + 1 }))
      const top = ranking[0] ?? null
      const firstFix = top?.findings[0] ?? null
      const result: Priority = {
        most_dangerous: top,
        first_fix: firstFix,
        explanation: firstFix ? placeholderExplanation(firstFix.code, lang) : null,
        ranking,
      }
      return result
    },
    async diff(id, against) {
      const curr = find(id)
      let prev: ScanRecord | undefined
      if (against === undefined) {
        prev = records.filter((x) => x.id < id).sort((a, b) => b.id - a.id)[0]
        if (!prev) {
          throw new ApiError(
            404,
            'no_previous_scan',
            'There is no earlier scan to compare with.',
            'Nu există o scanare anterioară cu care să se compare.',
          )
        }
      } else {
        prev = find(against)
      }
      return computeDiff(prev, curr)
    },
    // A data:/blob: URL would be an injection vector; the button is disabled via supportsReport.
    reportUrl: () => 'about:blank',
    async ask(id, question, lang) {
      find(id)
      if (/first|primul|prima/i.test(question)) {
        const { first_fix: fix } = await client.priority(id, lang)
        if (fix) {
          const title = placeholderExplanation(fix.code, lang).title
          const answer: Answer = {
            text:
              lang === 'ro'
                ? `Repară mai întâi dispozitivul ${fix.ip}: „${title}”.`
                : `Fix ${fix.ip} first: "${title}".`,
            grounded: true,
            source: 'rules',
            evidence: [`${fix.ip} ${fix.code}`],
          }
          return answer
        }
      }
      const answer: Answer = {
        text:
          lang === 'ro'
            ? 'Pot răspunde doar la întrebări despre ce a găsit această scanare, de exemplu ce dispozitiv să repari primul.'
            : 'I can only answer questions about what this scan found, for example which device to fix first.',
        grounded: false,
        source: 'rules',
        evidence: [],
      }
      return answer
    },
    explanation: async (code, lang) => placeholderExplanation(code, lang),
    inbox: async () => [],
    importInbox: async (name) => {
      throw new ApiError(
        404,
        'not_found',
        `Inbox file ${name} was not found.`,
        `Fișierul ${name} din inbox nu a fost găsit.`,
      )
    },
    async scopeCheck(target) {
      const allowed = inAllowedNet(target)
      const isPublic = /^\d{1,3}(\.\d{1,3}){3}(\/\d{1,2})?$/.test(target.trim()) && !allowed
      const result: ScopeCheck = {
        allowed,
        target,
        allowlist: [ALLOWED_NET],
        reason_en: allowed
          ? `${target} is inside your own network (${ALLOWED_NET}).`
          : isPublic
            ? `${target} is a public address on the internet, not part of your own network (${ALLOWED_NET}). Delvara refuses it.`
            : `${target} is outside the allowed network (${ALLOWED_NET}); Delvara refuses it.`,
        reason_ro: allowed
          ? `${target} se află în propria ta rețea (${ALLOWED_NET}).`
          : isPublic
            ? `${target} este o adresă publică de pe internet, nu face parte din propria ta rețea (${ALLOWED_NET}). Delvara o refuză.`
            : `${target} este în afara rețelei permise (${ALLOWED_NET}); Delvara îl refuză.`,
        network: { interface: 'wlan0', ip: '192.168.1.5', cidr: ALLOWED_NET, gateway: '192.168.1.1' },
      }
      return result
    },
    async deleteHistory() {
      const deleted = records.length
      records = []
      return { deleted, inbox_files_deleted: 0 }
    },
  }
  return client
}

export const mockClient = createMockClient()

/** Test helper: restore the shared mock client to its initial 8 scans. */
export function __resetMocks(): void {
  mockClient.__reset()
}

/** Test helper: add a custom AnalysisResult as a new scan and return its id. */
export function __injectMockScan(result: AnalysisResult): number {
  return mockClient.__inject(result)
}
