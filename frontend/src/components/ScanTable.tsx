import { Link } from 'react-router-dom'
import type { ScanSummary } from '../api/types'
import { useLang, useT } from '../i18n'
import { ScoreBadge } from './Badges'

export function formatDate(lang: string, iso: string): string {
  const d = new Date(iso)
  return Number.isNaN(d.getTime()) ? iso : d.toLocaleString(lang)
}

/** Table of scan summaries; file names and labels are untrusted text, rendered as text only. */
export function ScanTable({ scans }: { scans: ScanSummary[] }) {
  const t = useT()
  const { lang } = useLang()
  return (
    <div className="table-wrap" role="region" aria-label={t('scans.caption')} tabIndex={0}>
      <table>
        <caption className="visually-hidden">{t('scans.caption')}</caption>
        <thead>
          <tr>
            <th scope="col">{t('col.id')}</th>
            <th scope="col">{t('col.file')}</th>
            <th scope="col">{t('col.imported')}</th>
            <th scope="col">{t('col.label')}</th>
            <th scope="col">{t('col.score')}</th>
            <th scope="col">{t('col.devices')}</th>
            <th scope="col">{t('col.findings')}</th>
            <th scope="col">{t('col.status')}</th>
          </tr>
        </thead>
        <tbody>
          {scans.map((s) => (
            <tr key={s.id}>
              <th scope="row">{s.id}</th>
              <td>
                <Link to={`/scans/${s.id}`}>{s.file}</Link>
              </td>
              <td>{formatDate(lang, s.imported_at)}</td>
              <td>{s.label ?? t('common.dash')}</td>
              <td>
                {s.score === null ? t('common.dash') : s.score} <ScoreBadge score={s.score} />
              </td>
              <td>{s.device_count}</td>
              <td>{s.finding_count}</td>
              <td>
                <span aria-hidden="true">{s.ok ? '✓' : '✕'}</span> {s.ok ? t('status.ok') : t('status.failed')}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
