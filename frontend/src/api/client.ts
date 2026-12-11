import type {
  Answer,
  ApiErrorBody,
  Config,
  Deleted,
  Explanation,
  FindingCode,
  FindingView,
  Health,
  InboxFile,
  Lang,
  Priority,
  ScanDiff,
  ScanRecord,
  ScanSummary,
  ScopeCheck,
} from './types'

/** Error thrown by every client function. Carries both languages so the UI can pick one. */
export class ApiError extends Error {
  status: number
  code: string
  message_en: string
  message_ro: string

  constructor(status: number, code: string, message_en: string, message_ro: string) {
    super(message_en)
    this.name = 'ApiError'
    this.status = status
    this.code = code
    this.message_en = message_en
    this.message_ro = message_ro
  }
}

export const NETWORK_ERROR = new ApiError(
  0,
  'network_error',
  'Cannot reach the Delvara server. Is it running?',
  'Serverul Delvara nu poate fi contactat. Este pornit?',
)

function isEnvelope(body: unknown): body is ApiErrorBody {
  if (typeof body !== 'object' || body === null || !('error' in body)) return false
  const e = (body as { error: unknown }).error
  return (
    typeof e === 'object' &&
    e !== null &&
    typeof (e as Record<string, unknown>).message_en === 'string' &&
    typeof (e as Record<string, unknown>).message_ro === 'string'
  )
}

export function errorFromBody(status: number, body: unknown): ApiError {
  if (isEnvelope(body)) {
    const e = body.error
    return new ApiError(status, String(e.code), e.message_en, e.message_ro)
  }
  return new ApiError(
    status,
    'http_error',
    `The server answered with an unexpected error (HTTP ${status}).`,
    `Serverul a răspuns cu o eroare neașteptată (HTTP ${status}).`,
  )
}

/** Client-side guard so a huge file is rejected before it is uploaded. */
export function assertUploadSize(file: { size: number }, maxBytes: number): void {
  if (file.size > maxBytes) {
    // Decimal MB, matching the server's own 413 message (50000000 bytes -> "50 MB").
    const mb = Number((maxBytes / 1_000_000).toFixed(1))
    throw new ApiError(
      413,
      'file_too_large',
      `The file is larger than the ${mb} MB limit.`,
      `Fișierul depășește limita de ${mb} MB.`,
    )
  }
}

/** One method per REST route of contract §7. The mock client implements the same interface. */
export interface ApiClient {
  /** True when backed by in-memory demo data instead of the server. */
  readonly isMock: boolean
  /** False when the HTML report cannot be produced (mock mode): disable the button. */
  readonly supportsReport: boolean
  health(): Promise<Health>
  config(): Promise<Config>
  listScans(): Promise<ScanSummary[]>
  getScan(id: number): Promise<ScanRecord>
  uploadScan(file: File, label?: string): Promise<ScanRecord>
  findings(id: number, lang: Lang): Promise<FindingView[]>
  priority(id: number, lang: Lang): Promise<Priority>
  diff(id: number, against?: number): Promise<ScanDiff>
  reportUrl(id: number, lang: Lang): string
  ask(id: number, question: string, lang: Lang): Promise<Answer>
  explanation(code: FindingCode, lang: Lang): Promise<Explanation>
  inbox(): Promise<InboxFile[]>
  importInbox(name: string, label?: string): Promise<ScanRecord>
  scopeCheck(target: string): Promise<ScopeCheck>
  deleteHistory(): Promise<Deleted>
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response
  try {
    res = await fetch(path, init)
  } catch (err) {
    if (err instanceof DOMException && err.name === 'AbortError') throw err
    throw NETWORK_ERROR
  }
  let body: unknown = null
  try {
    body = await res.json()
  } catch {
    body = null
  }
  if (!res.ok) throw errorFromBody(res.status, body)
  return body as T
}

const json = (data: unknown): RequestInit => ({
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify(data),
})

export function createHttpClient(): ApiClient {
  const client: ApiClient = {
    isMock: false,
    supportsReport: true,
    health: () => request<Health>('/api/health'),
    config: () => request<Config>('/api/config'),
    listScans: () => request<ScanSummary[]>('/api/scans'),
    getScan: (id) => request<ScanRecord>(`/api/scans/${id}`),
    async uploadScan(file, label) {
      const cfg = await client.config()
      assertUploadSize(file, cfg.max_upload_bytes)
      const form = new FormData()
      form.append('file', file)
      if (label) form.append('label', label)
      return request<ScanRecord>('/api/scans', { method: 'POST', body: form })
    },
    findings: (id, lang) => request<FindingView[]>(`/api/scans/${id}/findings?lang=${lang}`),
    priority: (id, lang) => request<Priority>(`/api/scans/${id}/priority?lang=${lang}`),
    diff: (id, against) =>
      request<ScanDiff>(`/api/scans/${id}/diff${against === undefined ? '' : `?against=${against}`}`),
    reportUrl: (id, lang) => `/api/scans/${id}/report?lang=${lang}`,
    ask: (id, question, lang) => request<Answer>(`/api/scans/${id}/ask`, json({ question, lang })),
    explanation: (code, lang) =>
      request<Explanation>(`/api/explanations/${encodeURIComponent(code)}?lang=${lang}`),
    inbox: () => request<InboxFile[]>('/api/inbox'),
    importInbox: (name, label) =>
      request<ScanRecord>(`/api/inbox/${encodeURIComponent(name)}/import`, json({ label: label ?? null })),
    scopeCheck: (target) => request<ScopeCheck>(`/api/scope/check?target=${encodeURIComponent(target)}`),
    deleteHistory: () => request<Deleted>('/api/history', { method: 'DELETE' }),
  }
  return client
}
