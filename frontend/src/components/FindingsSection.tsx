import { useCallback, useEffect, useRef } from 'react'
import { useLocation, useSearchParams } from 'react-router-dom'
import { api } from '../api'
import type { Device, FindingView } from '../api/types'
import { useApi } from '../api/useApi'
import { deviceAnchor, findingKey } from '../lib/findingKey'
import { useLang, useT } from '../i18n'
import { SeverityBadge } from './Badges'
import { DeviceTypeLabel } from './DeviceTypeIcon'
import { FindingDrawer } from './FindingDrawer'
import { Loaded } from './StateViews'

interface Group {
  ip: string
  device: Device | null
  total: number
  views: FindingView[]
}

const byIp = (a: string, b: string) => a.localeCompare(b, undefined, { numeric: true })

/** Group by device IP; most dangerous device (total points) first, then IP numerically. */
function groupByDevice(views: FindingView[]): Group[] {
  const map = new Map<string, Group>()
  for (const v of views) {
    const g = map.get(v.finding.ip) ?? { ip: v.finding.ip, device: v.device, total: 0, views: [] }
    g.total += v.finding.points
    g.device = g.device ?? v.device
    g.views.push(v)
    map.set(v.finding.ip, g)
  }
  return [...map.values()].sort((a, b) => b.total - a.total || byIp(a.ip, b.ip))
}

function FindingsBody({ views }: { views: FindingView[] }) {
  const t = useT()
  const [params, setParams] = useSearchParams()
  const { hash } = useLocation()
  const buttons = useRef(new Map<string, HTMLButtonElement>())
  const selectedKey = params.get('finding')
  const prevKey = useRef<string | null>(null)
  const selected = selectedKey ? (views.find((v) => findingKey(v.finding) === selectedKey) ?? null) : null

  const setKey = useCallback(
    (key: string | null) =>
      setParams(
        (prev) => {
          const next = new URLSearchParams(prev)
          if (key === null) next.delete('finding')
          else next.set('finding', key)
          return next
        },
        { replace: true },
      ),
    [setParams],
  )

  // Return focus to the finding that opened the drawer once the dialog is gone.
  useEffect(() => {
    if (prevKey.current && !selectedKey) buttons.current.get(prevKey.current)?.focus()
    prevKey.current = selectedKey
  }, [selectedKey])

  // Content loads after navigation, so the browser cannot scroll to #device-... on its own.
  useEffect(() => {
    if (hash.length > 1) document.getElementById(decodeURIComponent(hash.slice(1)))?.scrollIntoView?.()
  }, [hash, views])

  if (views.length === 0) return <p className="positive">{t('findings.none')}</p>
  return (
    <>
      {groupByDevice(views).map((g) => (
        <section key={g.ip} id={deviceAnchor(g.ip)} className="finding-group" aria-labelledby={`${deviceAnchor(g.ip)}-h`}>
          <h3 id={`${deviceAnchor(g.ip)}-h`}>
            <span>{g.ip}</span> · <DeviceTypeLabel type={g.device?.device_type ?? 'unknown'} />
            {(g.device?.vendor || g.device?.hostname) && (
              <span className="muted small">
                {' '}
                {[g.device.vendor, g.device.hostname].filter(Boolean).join(' · ')}
              </span>
            )}
          </h3>
          <ul className="finding-list">
            {g.views.map((v) => {
              const key = findingKey(v.finding)
              return (
                <li key={key}>
                  <button
                    type="button"
                    className="finding-row"
                    aria-haspopup="dialog"
                    ref={(el) => {
                      if (el) buttons.current.set(key, el)
                      else buttons.current.delete(key)
                    }}
                    onClick={() => setKey(key)}
                  >
                    <SeverityBadge severity={v.finding.severity} />
                    <span className="finding-title">{v.explanation.title}</span>
                    <span className="muted">{t('findings.points', { points: v.finding.points })}</span>
                    <span className="muted">
                      {v.finding.port === null ? t('common.dash') : `${v.finding.protocol ?? 'tcp'}/${v.finding.port}`}
                    </span>
                  </button>
                </li>
              )
            })}
          </ul>
        </section>
      ))}
      {selected && <FindingDrawer view={selected} onClose={() => setKey(null)} />}
    </>
  )
}

export function FindingsSection({ scanId }: { scanId: number }) {
  const t = useT()
  const { lang } = useLang()
  // Explanations are language-specific: a language switch refetches while the old list (and an
  // open drawer) stays on screen.
  const state = useApi(
    useCallback(() => api.findings(scanId, lang), [scanId, lang]),
    { keepPrevious: true },
  )
  return (
    <>
      <h2>{t('findings.title')}</h2>
      <Loaded state={state}>{(views) => <FindingsBody views={views} />}</Loaded>
    </>
  )
}
