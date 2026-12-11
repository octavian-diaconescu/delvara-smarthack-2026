import { useCallback, useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { api } from '../api'
import type { Alert, Finding, FindingCode, Lang, PortRef, ScanDiff, ScanSummary } from '../api/types'
import { useApi } from '../api/useApi'
import { pickByLang, useLang, useT, type DictKey } from '../i18n'
import { ScoreBadge, SeverityBadge } from './Badges'
import { formatDate } from './ScanTable'
import { EmptyState, Loaded } from './StateViews'

const titleCache = new Map<string, string>()

/** Human titles for finding codes; fetches distinct missing codes in parallel, shows the code meanwhile. */
function useTitles(codes: string[], lang: Lang): (code: string) => string {
  const [, bump] = useState(0)
  const key = [...new Set(codes)].sort().join('|')
  useEffect(() => {
    let cancelled = false
    const missing = key === '' ? [] : key.split('|').filter((c) => !titleCache.has(`${lang}:${c}`))
    if (missing.length === 0) return
    void Promise.all(
      missing.map((code) =>
        api
          .explanation(code as FindingCode, lang)
          .then((e) => void titleCache.set(`${lang}:${code}`, e.title))
          .catch(() => undefined),
      ),
    ).then(() => {
      if (!cancelled) bump((n) => n + 1)
    })
    return () => {
      cancelled = true
    }
  }, [key, lang])
  return (code) => titleCache.get(`${lang}:${code}`) ?? code
}

const idOf = (v: string | null): number | null => {
  if (v === null || !/^\d+$/.test(v)) return null
  return Number(v)
}

export function ScanCompare({ scans }: { scans: ScanSummary[] }) {
  const t = useT()
  const { lang } = useLang()
  const [params, setParams] = useSearchParams()
  const byId = new Map(scans.map((s) => [s.id, s]))
  const okScans = scans.filter((s) => s.ok && s.score !== null).sort((a, b) => a.id - b.id)

  if (okScans.length < 2) return <EmptyState body={t('history.compareNeedTwo')} />

  const defAfter = okScans[okScans.length - 1].id
  const defBefore = okScans[okScans.length - 2].id
  const pick = (name: string, fallback: number) => {
    const n = idOf(params.get(name))
    return n !== null && byId.has(n) ? n : fallback
  }
  const after = pick('after', defAfter)
  const before = pick('before', defBefore)
  const set = (b: number, a: number) => setParams({ before: String(b), after: String(a) }, { replace: true })

  const label = (s: ScanSummary) =>
    t('history.option', {
      id: s.id,
      file: s.file,
      date: formatDate(lang, s.imported_at),
      score: s.ok && s.score !== null ? s.score : t('history.error'),
    })
  const options = [...scans]
    .sort((a, b) => b.id - a.id)
    .map((s) => (
      <option key={s.id} value={s.id}>
        {label(s)}
      </option>
    ))

  const failed = !(byId.get(before)?.ok && byId.get(after)?.ok)

  return (
    <div>
      <div className="compare-controls">
        <label className="field">
          <span>{t('history.before')}</span>
          <select value={before} onChange={(e) => set(Number(e.target.value), after)}>
            {options}
          </select>
        </label>
        <label className="field">
          <span>{t('history.after')}</span>
          <select value={after} onChange={(e) => set(before, Number(e.target.value))}>
            {options}
          </select>
        </label>
        <button type="button" onClick={() => set(after, before)}>
          {t('history.swap')}
        </button>
      </div>
      {before === after ? (
        <p className="muted">{t('history.pickSame')}</p>
      ) : failed ? (
        <p className="muted">{t('history.pickFailed')}</p>
      ) : (
        <DiffResult before={before} after={after} />
      )}
    </div>
  )
}

function DiffResult({ before, after }: { before: number; after: number }) {
  const state = useApi(
    useCallback(() => api.diff(after, before), [after, before]),
    { keepPrevious: true },
  )
  return <Loaded state={state}>{(diff) => <DiffView diff={diff} />}</Loaded>
}

const ALERT_KIND: Record<Alert['kind'], { icon: string; key: DictKey }> = {
  new_device: { icon: '＋', key: 'history.alertNewDevice' },
  new_port: { icon: '⚠', key: 'history.alertNewPort' },
}

function portText(p: PortRef): string {
  return `${p.ip} · ${p.protocol}/${p.port}${p.service ? ` (${p.service})` : ''}`
}

function DiffView({ diff }: { diff: ScanDiff }) {
  const t = useT()
  const { lang } = useLang()
  const title = useTitles([...diff.new_findings, ...diff.resolved_findings].map((f) => f.code), lang)
  const { score_prev: sp, score_curr: sc } = diff
  const delta = sp !== null && sc !== null ? sc - sp : null
  const dash = t('common.dash')

  const chips: [DictKey, number][] = [
    ['history.chipFixed', diff.resolved_findings.length],
    ['history.chipNew', diff.new_findings.length],
    ['history.chipNewDevices', diff.new_devices.length],
    ['history.chipGone', diff.removed_devices.length],
    ['history.chipOpened', diff.opened_ports.length],
    ['history.chipClosed', diff.closed_ports.length],
  ]
  const nothing = chips.every(([, n]) => n === 0) && delta === 0

  const findingList = (heading: DictKey, list: Finding[]) =>
    list.length > 0 && (
      <section>
        <h3>{t(heading)}</h3>
        <ul className="plain-list">
          {list.map((f, i) => (
            <li key={`${f.ip}-${f.code}-${f.port}-${i}`}>
              <SeverityBadge severity={f.severity} /> <strong>{title(f.code)}</strong>
              <span className="muted">
                {' '}
                · {f.ip}
                {f.port !== null ? ` · ${f.protocol ?? 'tcp'}/${f.port}` : ''}
              </span>
            </li>
          ))}
        </ul>
      </section>
    )
  const textList = (heading: DictKey, items: string[]) =>
    items.length > 0 && (
      <section>
        <h3>{t(heading)}</h3>
        <ul className="plain-list">
          {items.map((s) => (
            <li key={s}>{s}</li>
          ))}
        </ul>
      </section>
    )

  return (
    <div className="diff">
      {diff.alerts.length > 0 && (
        <div role="status" className="alert-banner">
          <h3>
            <span aria-hidden="true">⚠</span> {t('history.alertsTitle')}
          </h3>
          <ul className="plain-list">
            {diff.alerts.map((a, i) => (
              <li key={`${a.kind}-${a.ip}-${a.port}-${i}`}>
                <strong>
                  <span aria-hidden="true">{ALERT_KIND[a.kind].icon}</span> {t(ALERT_KIND[a.kind].key)}
                </strong>
                {': '}
                {pickByLang(lang, 'message', a)}
              </li>
            ))}
          </ul>
        </div>
      )}
      <div className="card">
        <p>
          {/* Arrows are visual only; screen readers get "Score went from 60 to 100". */}
          <span className="score-big" aria-hidden="true">
            {t('history.scoreLine', { before: sp ?? dash, after: sc ?? dash })}
          </span>
          <span className="visually-hidden">
            {t('history.scoreLineSpoken', { before: sp ?? dash, after: sc ?? dash })}
          </span>
          <ScoreBadge score={sp} /> <span aria-hidden="true">→</span> <ScoreBadge score={sc} />
        </p>
        {delta !== null && (
          <p>
            <strong>
              <span aria-hidden="true">{delta > 0 ? '▲' : delta < 0 ? '▼' : '＝'}</span>{' '}
              {delta > 0
                ? t('history.scoreUp', { n: delta })
                : delta < 0
                  ? t('history.scoreDown', { n: -delta })
                  : t('history.scoreSame')}
            </strong>
          </p>
        )}
      </div>
      <ul className="badge-list chip-list">
        {chips.map(([key, n]) => (
          <li key={key} className="badge badge-info">
            {t(key, { n })}
          </li>
        ))}
      </ul>
      {nothing && <p className="muted">{t('history.noChanges')}</p>}
      {findingList('history.fixedTitle', diff.resolved_findings)}
      {findingList('history.newTitle', diff.new_findings)}
      {textList('history.newDevicesTitle', diff.new_devices)}
      {textList('history.goneTitle', diff.removed_devices)}
      {textList('history.openedTitle', diff.opened_ports.map(portText))}
      {textList('history.closedTitle', diff.closed_ports.map(portText))}
      <p className="muted small">{t('history.identity')}</p>
    </div>
  )
}
