import { useCallback, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import type {
  Device,
  DeviceRisk,
  Finding,
  FindingView,
  Lang,
  Priority,
  ScanRecord,
  ScanSummary,
  Severity,
} from '../api/types'
import { useApi } from '../api/useApi'
import { ScoreBadge, SeverityBadge, scoreBand } from '../components/Badges'
import { DeviceTypeLabel } from '../components/DeviceTypeIcon'
import { Page } from '../components/Page'
import { formatDate } from '../components/ScanTable'
import { EmptyState, Loaded } from '../components/StateViews'
import { useLang, useT, type DictKey } from '../i18n'
import { deviceAnchor, findingKey } from '../lib/findingKey'

interface DashboardData {
  /** Newest scan overall; shown in the notice when it failed. */
  newest: ScanSummary | null
  scan: ScanRecord | null
  priority: Priority | null
  views: FindingView[]
}

const newestOf = (scans: ScanSummary[]) =>
  scans.reduce<ScanSummary | null>((a, s) => (a === null || s.id > a.id ? s : a), null)

async function loadDashboard(lang: Lang): Promise<DashboardData> {
  const scans = await api.listScans()
  const newest = newestOf(scans)
  const ok = newestOf(scans.filter((s) => s.ok))
  if (!ok) return { newest, scan: null, priority: null, views: [] }
  const [scan, priority, views] = await Promise.all([
    api.getScan(ok.id),
    api.priority(ok.id, lang),
    api.findings(ok.id, lang),
  ])
  return { newest, scan, priority, views }
}

const SEVERITIES: Severity[] = ['high', 'medium', 'low', 'info']

/** The finding with the most points (ties: lower port first). */
function topFinding(findings: Finding[]): Finding | null {
  return findings.reduce<Finding | null>(
    (best, f) =>
      best === null || f.points > best.points || (f.points === best.points && (f.port ?? 0) < (best.port ?? 0))
        ? f
        : best,
    null,
  )
}

function MostDangerous({
  risk,
  device,
  why,
  scanId,
}: {
  risk: DeviceRisk | null
  device: Device | null
  why: string | null
  scanId: number
}) {
  const t = useT()
  if (!risk) {
    return (
      <section className="card dash-card dash-card-good" aria-labelledby="dash-danger">
        <h2 id="dash-danger">
          <span aria-hidden="true">✓ </span>
          {t('dashboard.dangerNoneTitle')}
        </h2>
        <p>{t('dashboard.dangerNoneBody')}</p>
      </section>
    )
  }
  const top = topFinding(risk.findings)
  const type = device?.device_type ?? risk.device_type
  return (
    <section className="card dash-card" aria-labelledby="dash-danger">
      <h2 id="dash-danger">{t('dashboard.dangerTitle')}</h2>
      <p className="dash-big">
        <span>{risk.ip}</span> · <DeviceTypeLabel type={type} />
      </p>
      <p className="muted">
        {device?.vendor ?? t('common.dash')} · {device?.hostname ?? t('common.dash')}
      </p>
      <p>
        {t('dashboard.risk', { points: risk.risk_points })} {top && <SeverityBadge severity={top.severity} />}
      </p>
      {why && <p className="dash-why">{t('dashboard.why', { title: why })}</p>}
      <p>
        <Link to={`/scans/${scanId}#${deviceAnchor(risk.ip)}`}>{t('dashboard.deviceProblems')}</Link>
      </p>
    </section>
  )
}

function DoThisFirst({ priority, scanId }: { priority: Priority; scanId: number }) {
  const t = useT()
  const [open, setOpen] = useState(false)
  const { first_fix: fix, explanation } = priority
  if (!fix || !explanation) {
    return (
      <section className="card dash-card" aria-labelledby="dash-fix">
        <h2 id="dash-fix">{t('dashboard.fixTitle')}</h2>
        <p>{t('dashboard.fixNone')}</p>
      </section>
    )
  }
  return (
    <section className="card dash-card" aria-labelledby="dash-fix">
      <h2 id="dash-fix">{t('dashboard.fixTitle')}</h2>
      <p className="dash-sub">
        <strong>{explanation.title}</strong> <span className="muted">{t('dashboard.fixOn', { ip: fix.ip })}</span>
      </p>
      {explanation.steps.length > 0 && (
        <p className="dash-big">{t('dashboard.step1', { step: explanation.steps[0] })}</p>
      )}
      <div className="dash-actions">
        {explanation.steps.length > 0 && (
          <button type="button" aria-expanded={open} aria-controls="dash-steps" onClick={() => setOpen((o) => !o)}>
            {open ? t('dashboard.hideSteps') : t('dashboard.showSteps')}
          </button>
        )}
        <Link to={`/scans/${scanId}?finding=${encodeURIComponent(findingKey(fix))}`}>{t('dashboard.seeDetails')}</Link>
      </div>
      <div id="dash-steps" hidden={!open}>
        <p>{explanation.summary}</p>
        <ol>
          {explanation.steps.map((s, i) => (
            <li key={i}>{s}</li>
          ))}
        </ol>
      </div>
    </section>
  )
}

function DevicesTable({ devices, ranking }: { devices: Device[]; ranking: DeviceRisk[] }) {
  const t = useT()
  const byIp = new Map(devices.map((d) => [d.ip, d]))
  const risk = new Map(ranking.map((r) => [r.ip, r]))
  const ranked = ranking.map(
    (r) =>
      byIp.get(r.ip) ??
      ({ ip: r.ip, mac_masked: null, vendor: null, hostname: null, device_type: r.device_type, ports: [], status: '' } as Device),
  )
  const rest = devices
    .filter((d) => !risk.has(d.ip))
    .sort((a, b) => a.ip.localeCompare(b.ip, undefined, { numeric: true }))
  const rows = [...ranked, ...rest]
  return (
    <>
      <h2 id="dash-devices">{t('dashboard.devicesTitle')}</h2>
      <div className="table-wrap" role="region" aria-label={t('dashboard.devicesCaption')} tabIndex={0}>
        <table>
          <caption className="visually-hidden">{t('dashboard.devicesCaption')}</caption>
          <thead>
            <tr>
              <th scope="col">{t('col.ip')}</th>
              <th scope="col">{t('col.mac')}</th>
              <th scope="col">{t('col.vendor')}</th>
              <th scope="col">{t('col.hostname')}</th>
              <th scope="col">{t('col.type')}</th>
              <th scope="col">{t('col.openPorts')}</th>
              <th scope="col">{t('col.problems')}</th>
              <th scope="col">{t('col.severity')}</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((d) => {
              const findings = risk.get(d.ip)?.findings ?? []
              const counts = SEVERITIES.map<[Severity, number]>((s) => [
                s,
                findings.filter((f) => f.severity === s).length,
              ]).filter(([, n]) => n > 0)
              return (
                <tr key={d.ip}>
                  <th scope="row">{d.ip}</th>
                  <td>{d.mac_masked ?? t('common.dash')}</td>
                  <td>{d.vendor ?? t('common.dash')}</td>
                  <td>{d.hostname ?? t('common.dash')}</td>
                  <td>
                    <DeviceTypeLabel type={d.device_type} />
                  </td>
                  <td>{d.ports.filter((p) => p.state === 'open').length}</td>
                  <td>{findings.length}</td>
                  <td>
                    {counts.length === 0 ? (
                      t('dashboard.noProblems')
                    ) : (
                      <span className="badge-list">
                        {counts.map(([s, n]) => (
                          <SeverityBadge key={s} severity={s} count={n} />
                        ))}
                      </span>
                    )}
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
    </>
  )
}

function FailedNotice({ newest }: { newest: ScanSummary }) {
  const t = useT()
  return (
    <p className="notice" role="note">
      {t('dashboard.failedNotice', { file: newest.file })}{' '}
      <Link to={`/scans/${newest.id}`}>{t('dashboard.openFailed')}</Link>
    </p>
  )
}

function Dashboard({ data }: { data: DashboardData }) {
  const t = useT()
  const { lang } = useLang()
  const { newest, scan, priority, views } = data
  const notice = newest && !newest.ok ? <FailedNotice newest={newest} /> : null
  if (!scan || !priority) {
    return (
      <>
        {notice}
        <EmptyState
          title={t('dashboard.emptyTitle')}
          body={t('dashboard.emptyBody')}
          linkTo="/scans"
          linkLabel={t('dashboard.goToScans')}
        />
      </>
    )
  }
  const { result } = scan
  const band = scoreBand(result.score)
  const risk = priority.most_dangerous
  const topF = risk ? topFinding(risk.findings) : null
  const why = topF
    ? (views.find((v) => v.finding.ip === topF.ip && v.finding.port === topF.port && v.finding.code === topF.code)
        ?.explanation.title ?? null)
    : null
  const date = formatDate(lang, result.scan_started ?? scan.imported_at)
  return (
    <>
      {notice}
      <section className="card dash-hero" aria-label={t('dashboard.scoreLabel')}>
        <p className="dash-score">
          <span className="score-big">{result.score ?? t('common.dash')}</span>
          <span className="muted">{t('dashboard.scoreOutOf')}</span> <ScoreBadge score={result.score} />
        </p>
        <p className="dash-big">{t(`dashboard.band.${band}` as DictKey)}</p>
        <p className="muted">
          {t('dashboard.meta', {
            file: scan.file,
            date,
            devices: result.devices.length,
            problems: result.findings.length,
          })}
        </p>
      </section>
      <div className="dash-cards">
        <MostDangerous
          risk={risk}
          device={risk ? (result.devices.find((d) => d.ip === risk.ip) ?? null) : null}
          why={why}
          scanId={scan.id}
        />
        <DoThisFirst priority={priority} scanId={scan.id} />
      </div>
      <DevicesTable devices={result.devices} ranking={priority.ranking} />
    </>
  )
}

export function DashboardPage() {
  const t = useT()
  const { lang } = useLang()
  // `lang` is a dependency: explanations are language-specific, so a language change refetches.
  // keepPrevious: the page stays on screen (and "See all steps" stays open) while it re-fetches.
  const state = useApi(
    useCallback(() => loadDashboard(lang), [lang]),
    { keepPrevious: true },
  )
  return (
    <Page title={t('title.dashboard')}>
      <Loaded state={state}>{(data) => <Dashboard data={data} />}</Loaded>
    </Page>
  )
}
