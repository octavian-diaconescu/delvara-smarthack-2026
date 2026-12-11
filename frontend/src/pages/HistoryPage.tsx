import { useCallback } from 'react'
import { api } from '../api'
import { useApi } from '../api/useApi'
import { Page } from '../components/Page'
import { ScanTable } from '../components/ScanTable'
import { EmptyState, Loaded } from '../components/StateViews'
import { useT } from '../i18n'

export function HistoryPage() {
  const t = useT()
  const state = useApi(useCallback(() => api.listScans(), []))
  return (
    <Page title={t('title.history')}>
      <p className="muted">{t('history.intro')}</p>
      {/* Extension points (P7/P8): trend, compare A vs B, alerts, "delete my history". */}
      <Loaded state={state}>
        {(scans) => (scans.length === 0 ? <EmptyState body={t('history.empty')} /> : <ScanTable scans={scans} />)}
      </Loaded>
    </Page>
  )
}
