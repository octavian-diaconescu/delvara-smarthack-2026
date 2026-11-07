import type { ScanSummary } from '../api/types'
import { useLang, useT } from '../i18n'
import { ScoreBadge } from './Badges'
import { formatDate } from './ScanTable'

const W = 600
const H = 220
const PAD_X = 40
const PAD_TOP = 28
const PAD_BOTTOM = 36

/**
 * Score history, oldest -> newest. The SVG is a decoration (aria-hidden); every value in it is
 * also present as visible text (sequence line + table), with a band word next to each score.
 */
export function ScoreTrend({ scans }: { scans: ScanSummary[] }) {
  const t = useT()
  const { lang } = useLang()
  const ordered = [...scans].sort((a, b) => a.id - b.id)
  const okCount = ordered.filter((s) => s.ok && s.score !== null).length
  const errorWord = t('history.error')
  const sequence = ordered.map((s) => (s.ok && s.score !== null ? String(s.score) : errorWord)).join(' → ')
  const spoken = ordered
    .map((s) => (s.ok && s.score !== null ? String(s.score) : errorWord))
    .join(t('history.trendThen'))

  const x = (i: number) => (ordered.length === 1 ? W / 2 : PAD_X + (i * (W - 2 * PAD_X)) / (ordered.length - 1))
  const y = (score: number) => PAD_TOP + ((100 - score) * (H - PAD_TOP - PAD_BOTTOM)) / 100
  const line = ordered
    .map((s, i) => (s.ok && s.score !== null ? `${x(i)},${y(s.score)}` : null))
    .filter((p): p is string => p !== null)
    .join(' ')

  return (
    <div>
      {okCount >= 2 && (
        <svg className="trend-chart" viewBox={`0 0 ${W} ${H}`} aria-hidden="true" focusable="false">
          <line x1={PAD_X} x2={W - PAD_X} y1={y(0)} y2={y(0)} className="trend-axis" />
          <line x1={PAD_X} x2={W - PAD_X} y1={y(100)} y2={y(100)} className="trend-axis" />
          <polyline points={line} className="trend-line" fill="none" />
          {ordered.map((s, i) =>
            s.ok && s.score !== null ? (
              <g key={s.id}>
                <circle cx={x(i)} cy={y(s.score)} r={5} className="trend-dot" />
                <text x={x(i)} y={y(s.score) - 10} textAnchor="middle" className="trend-label">
                  {s.score}
                </text>
              </g>
            ) : (
              <g key={s.id}>
                <path d={`M${x(i) - 6},${y(0) - 12} l12,12 m0,-12 l-12,12`} className="trend-x" fill="none" />
                <text x={x(i)} y={y(0) + 18} textAnchor="middle" className="trend-label">
                  {errorWord}
                </text>
              </g>
            ),
          )}
        </svg>
      )}
      {okCount < 2 && ordered.length > 0 && <p className="muted">{t('history.trendNote')}</p>}
      <div data-testid="trend-text">
        <p>
          <strong aria-hidden="true">{t('history.trendSequence', { scores: sequence })}</strong>
          <span className="visually-hidden">
            {t('history.trendSequence', { scores: spoken })}
          </span>
        </p>
        {/* The sequence line above is the text alternative; the per-scan table is on demand so the
            before/after comparison (live check 6) stays near the top of the page. */}
        <details className="trend-details">
          <summary>{t('history.trendShowTable')}</summary>
        <div className="table-wrap" role="region" aria-label={t('history.trendCaption')} tabIndex={0}>
          <table>
            <caption className="visually-hidden">{t('history.trendCaption')}</caption>
            <thead>
              <tr>
                <th scope="col">{t('col.file')}</th>
                <th scope="col">{t('col.imported')}</th>
                <th scope="col">{t('col.score')}</th>
              </tr>
            </thead>
            <tbody>
              {ordered.map((s) => (
                <tr key={s.id}>
                  <th scope="row">{s.file}</th>
                  <td>{formatDate(lang, s.imported_at)}</td>
                  <td>
                    {s.ok && s.score !== null ? (
                      <>
                        {s.score} <ScoreBadge score={s.score} />
                      </>
                    ) : (
                      errorWord
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        </details>
      </div>
    </div>
  )
}
