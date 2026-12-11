import { useCallback } from 'react'
import { Link, useParams } from 'react-router-dom'
import { api, ApiError } from '../api'
import { useApi } from '../api/useApi'
import { AskBox } from '../components/AskBox'
import { ScoreBadge } from '../components/Badges'
import { FindingsSection } from '../components/FindingsSection'
import { Page } from '../components/Page'
import { ScanErrorView } from '../components/ScanErrorView'
import { ReportButton } from '../components/ReportButton'
import { formatDate } from '../components/ScanTable'
import { Loaded } from '../components/StateViews'
import { useLang, useT, type DictKey } from '../i18n'
import type { ScanRecord } from '../api/types'

function Detail({ record }: { record: ScanRecord }) {
  const t = useT()
  const { lang } = useLang()
  const { result } = record
  return (
    <>
      <p className="muted">{t('scanDetail.file', { file: record.file })}</p>
      <p className="muted">{t('scanDetail.imported', { date: formatDate(lang, record.imported_at) })}</p>
      {!result.ok ? (
        <ScanErrorView record={record} />
      ) : (
        <>
          <p>
            <span className="muted">{t('dashboard.scoreLabel')}: </span>
            <span className="score-big">{result.score ?? t('common.dash')}</span>
            <ScoreBadge score={result.score} />
          </p>
          <ReportButton scanId={record.id} />
          <FindingsSection scanId={record.id} />
          <h2>{t('scanDetail.devicesTitle')}</h2>
          {result.devices.length === 0 ? (
            <p>{t('scanDetail.noDevices')}</p>
          ) : (
            <div className="table-wrap" role="region" aria-label={t('scanDetail.devicesCaption')} tabIndex={0}>
              <table>
                <caption className="visually-hidden">{t('scanDetail.devicesCaption')}</caption>
                <thead>
                  <tr>
                    <th scope="col">{t('col.ip')}</th>
                    <th scope="col">{t('col.mac')}</th>
                    <th scope="col">{t('col.vendor')}</th>
                    <th scope="col">{t('col.hostname')}</th>
                    <th scope="col">{t('col.type')}</th>
                    <th scope="col">{t('col.openPorts')}</th>
                  </tr>
                </thead>
                <tbody>
                  {result.devices.map((d) => (
                    <tr key={d.ip}>
                      <th scope="row">{d.ip}</th>
                      <td>{d.mac_masked ?? t('common.dash')}</td>
                      <td>{d.vendor ?? t('common.dash')}</td>
                      <td>{d.hostname ?? t('common.dash')}</td>
                      <td>{t(`deviceType.${d.device_type}` as DictKey)}</td>
                      <td>{d.ports.filter((p) => p.state === 'open').length}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          <AskBox scanId={record.id} />
        </>
      )}
    </>
  )
}

function NotFoundScan() {
  const t = useT()
  return (
    <div className="card">
      <h2>{t('scanNotFound.title')}</h2>
      <p>{t('scanNotFound.body')}</p>
      <div className="action-row">
        <Link className="button button-primary" to="/scans">
          {t('scanNotFound.toScans')}
        </Link>
        <Link to="/">{t('scanNotFound.toDashboard')}</Link>
      </div>
    </div>
  )
}

export function ScanDetailPage() {
  const t = useT()
  const { id } = useParams()
  const scanId = Number(id)
  const valid = /^\d+$/.test(id ?? '') && Number.isSafeInteger(scanId) && scanId > 0
  const load = useCallback(() => (valid ? api.getScan(scanId) : Promise.reject(new Error('bad id'))), [valid, scanId])
  const state = useApi(load)
  const notFound = !valid || (state.error instanceof ApiError && state.error.status === 404)
  return (
    <Page title={t('title.scanDetail', { id: id ?? '' })}>
      <p>
        <Link to="/scans">{t('scanDetail.back')}</Link>
      </p>
      {notFound ? <NotFoundScan /> : <Loaded state={state}>{(record) => <Detail key={record.id} record={record} />}</Loaded>}
    </Page>
  )
}
