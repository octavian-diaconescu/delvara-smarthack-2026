import { useCallback } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import { useApi } from '../api/useApi'
import { ScoreBadge } from '../components/Badges'
import { Page } from '../components/Page'
import { EmptyState, Loaded } from '../components/StateViews'
import { useT } from '../i18n'

export function DashboardPage() {
  const t = useT()
  const state = useApi(useCallback(() => api.listScans(), []))
  return (
    <Page title={t('title.dashboard')}>
      <Loaded state={state}>
        {(scans) => {
          // Extension point (P5): replace this card with score + "most dangerous" / "do this first" cards.
          const latest = scans.reduce<(typeof scans)[number] | null>((a, s) => (a === null || s.id > a.id ? s : a), null)
          if (!latest) {
            return (
              <EmptyState
                title={t('dashboard.emptyTitle')}
                body={t('dashboard.emptyBody')}
                linkTo="/scans"
                linkLabel={t('dashboard.goToScans')}
              />
            )
          }
          return (
            <section className="card" aria-labelledby="latest-scan">
              <h2 id="latest-scan">{t('dashboard.latest')}</h2>
              <p className="muted">{t('dashboard.file', { file: latest.file })}</p>
              {latest.score === null ? (
                <p>{t('dashboard.noScore')}</p>
              ) : (
                <p>
                  <span className="muted">{t('dashboard.scoreLabel')}: </span>
                  <span className="score-big">{latest.score}</span>
                  <ScoreBadge score={latest.score} />
                </p>
              )}
              <Link to={`/scans/${latest.id}`}>{t('dashboard.viewScan')}</Link>
            </section>
          )
        }}
      </Loaded>
    </Page>
  )
}
