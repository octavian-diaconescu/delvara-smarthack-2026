import { api } from '../api'
import { useApi } from '../api/useApi'
import type { Config, Health, Lang } from '../api/types'
import { Page } from '../components/Page'
import { ScopeCheckPanel } from '../components/ScopeCheckPanel'
import { Loaded } from '../components/StateViews'
import { useLang, useT } from '../i18n'

async function loadAbout(): Promise<{ health: Health; config: Config }> {
  const [health, config] = await Promise.all([api.health(), api.config()])
  return { health, config }
}

export function SettingsPage() {
  const t = useT()
  const { lang, setLang } = useLang()
  const about = useApi(loadAbout)
  return (
    <Page title={t('title.settings')}>
      <section className="card" aria-labelledby="settings-language">
        <h2 id="settings-language">{t('settings.languageTitle')}</h2>
        <p className="muted">{t('settings.languageHelp')}</p>
        <div className="field">
          <label htmlFor="lang-select">{t('settings.languageSelect')}</label>
          <select id="lang-select" value={lang} onChange={(e) => setLang(e.target.value as Lang)}>
            <option value="en" lang="en">
              English
            </option>
            <option value="ro" lang="ro">
              Română
            </option>
          </select>
        </div>
      </section>
      <ScopeCheckPanel />
      <section className="card" aria-labelledby="settings-about">
        <h2 id="settings-about">{t('settings.aboutTitle')}</h2>
        <Loaded state={about}>
          {({ health, config }) => (
            <dl>
              <dt>{t('settings.version')}</dt>
              <dd>{health.version}</dd>
              <dt>{t('settings.llm')}</dt>
              <dd>{config.llm_enabled ? t('settings.llmOn') : t('settings.llmOff')}</dd>
              <dt>{t('settings.provider')}</dt>
              <dd>{config.llm_provider}</dd>
            </dl>
          )}
        </Loaded>
      </section>
    </Page>
  )
}
