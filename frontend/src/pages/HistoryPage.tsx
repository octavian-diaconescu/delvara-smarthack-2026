import { useCallback, useState } from 'react'
import { api } from '../api'
import type { Deleted } from '../api/types'
import { useApi } from '../api/useApi'
import { DeleteHistory } from '../components/DeleteHistory'
import { Page } from '../components/Page'
import { ScanCompare } from '../components/ScanCompare'
import { ScanTable } from '../components/ScanTable'
import { ScoreTrend } from '../components/ScoreTrend'
import { EmptyState, Loaded } from '../components/StateViews'
import { useT } from '../i18n'

export function HistoryPage() {
  const t = useT()
  const state = useApi(
    useCallback(() => api.listScans(), []),
    { keepPrevious: true },
  )
  const [deleted, setDeleted] = useState<Deleted | null>(null)
  const { reload } = state

  return (
    <Page title={t('title.history')}>
      <p className="muted">{t('history.intro')}</p>
      <Loaded state={state}>
        {(scans) => (
          <>
            <h2>{t('history.trendTitle')}</h2>
            {scans.length === 0 ? <p className="muted">{t('history.empty')}</p> : <ScoreTrend scans={scans} />}
            <h2>{t('history.compareTitle')}</h2>
            <ScanCompare scans={scans} />
            <h2>{t('history.allTitle')}</h2>
            {scans.length === 0 ? <EmptyState body={t('history.empty')} /> : <ScanTable scans={scans} />}
          </>
        )}
      </Loaded>
      <section className="danger-zone">
        <h2>{t('history.deleteTitle')}</h2>
        <p>{t('history.deleteIntro')}</p>
        {deleted !== null && (
          <p role="status" className="positive">
            {t('history.deleted', { deleted: deleted.deleted, inbox: deleted.inbox_files_deleted })}
          </p>
        )}
        <DeleteHistory
          onDeleted={(r) => {
            setDeleted(r)
            reload()
          }}
        />
      </section>
    </Page>
  )
}
