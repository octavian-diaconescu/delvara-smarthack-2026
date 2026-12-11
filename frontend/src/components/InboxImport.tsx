import { useCallback, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api, ApiError } from '../api'
import { useApi } from '../api/useApi'
import { pickByLang, useLang, useT } from '../i18n'
import { formatDate } from './ScanTable'
import { Loaded } from './StateViews'

function formatSize(bytes: number): string {
  if (bytes >= 1_000_000) return `${(bytes / 1_000_000).toFixed(1)} MB`
  return `${Math.max(1, Math.round(bytes / 1000))} KB`
}

/** "Import a live scan": lists files in the server inbox and imports one into the history. */
export function InboxImport() {
  const t = useT()
  const { lang } = useLang()
  const navigate = useNavigate()
  const state = useApi(useCallback(() => api.inbox(), []))
  const [busyName, setBusyName] = useState<string | null>(null)
  const [failure, setFailure] = useState<{ name: string; error: unknown } | null>(null)

  async function doImport(name: string) {
    setBusyName(name)
    setFailure(null)
    try {
      const record = await api.importInbox(name)
      navigate(`/scans/${record.id}`)
    } catch (err) {
      setFailure({ name, error: err })
      setBusyName(null)
    }
  }

  // Derived at render time so a language switch updates the message without re-importing.
  const reason = failure
    ? failure.error instanceof ApiError
      ? pickByLang(lang, 'message', failure.error)
      : t('common.errorUnknown')
    : ''

  return (
    <section className="card" aria-labelledby="inbox-title">
      <h2 id="inbox-title">{t('inbox.title')}</h2>
      <p className="muted">{t('inbox.intro')}</p>
      <Loaded state={state}>
        {(files) =>
          files.length === 0 ? (
            <p>
              {t('inbox.emptyBefore')}
              <code>delvara scan --confirm</code>
              {t('inbox.emptyAfter')}
            </p>
          ) : (
            <div className="table-wrap" role="region" aria-label={t('inbox.caption')} tabIndex={0}>
              <table>
                <caption className="visually-hidden">{t('inbox.caption')}</caption>
                <thead>
                  <tr>
                    <th scope="col">{t('col.file')}</th>
                    <th scope="col">{t('col.size')}</th>
                    <th scope="col">{t('col.modified')}</th>
                    <th scope="col">{t('col.action')}</th>
                  </tr>
                </thead>
                <tbody>
                  {files.map((f) => (
                    <tr key={f.name}>
                      <th scope="row">{f.name}</th>
                      <td>{formatSize(f.size)}</td>
                      <td>{formatDate(lang, f.modified)}</td>
                      <td>
                        <button
                          type="button"
                          aria-label={t('inbox.importAria', { name: f.name })}
                          disabled={busyName !== null}
                          onClick={() => void doImport(f.name)}
                        >
                          {busyName === f.name ? t('inbox.importing') : t('inbox.import')}
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )
        }
      </Loaded>
      <div aria-live="polite">
        {failure && (
          <p role="alert" className="field-error">
            {t('inbox.importFailed', { name: failure.name, reason })}
          </p>
        )}
      </div>
      <button type="button" onClick={state.reload}>
        {t('inbox.refresh')}
      </button>
    </section>
  )
}
