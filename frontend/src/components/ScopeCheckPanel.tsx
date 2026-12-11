import { useId, useState, type FormEvent } from 'react'
import { api } from '../api'
import type { ScopeCheck } from '../api/types'
import { pickByLang, useLang, useT } from '../i18n'
import { ErrorView } from './StateViews'

const EXAMPLES = ['8.8.8.8', '192.168.1.0/24']

/** Asks the server whether a target would be allowed. It only checks, it never scans. */
export function ScopeCheckPanel() {
  const t = useT()
  const { lang } = useLang()
  const id = useId()
  const [target, setTarget] = useState('')
  const [busy, setBusy] = useState(false)
  const [invalid, setInvalid] = useState(false)
  const [result, setResult] = useState<ScopeCheck | null>(null)
  const [error, setError] = useState<unknown>(null)

  async function check(value: string) {
    const trimmed = value.trim()
    if (trimmed === '') {
      setInvalid(true)
      return
    }
    setInvalid(false)
    setBusy(true)
    setError(null)
    try {
      setResult(await api.scopeCheck(trimmed))
    } catch (err) {
      setResult(null)
      setError(err)
    } finally {
      setBusy(false)
    }
  }

  function onSubmit(e: FormEvent) {
    e.preventDefault()
    void check(target)
  }

  return (
    <section className="card" aria-labelledby="settings-scope">
      <h2 id="settings-scope">{t('scope.title')}</h2>
      <p className="muted">{t('scope.help')}</p>
      <form onSubmit={onSubmit}>
        <div className="field">
          <label htmlFor={`${id}-target`}>{t('scope.label')}</label>
          <input
            id={`${id}-target`}
            type="text"
            inputMode="text"
            autoComplete="off"
            spellCheck={false}
            maxLength={100}
            value={target}
            aria-invalid={invalid}
            aria-describedby={invalid ? `${id}-err` : undefined}
            onChange={(e) => setTarget(e.target.value)}
          />
          {invalid && (
            <span id={`${id}-err`} role="alert" className="field-error">
              {t('scope.empty')}
            </span>
          )}
        </div>
        <div className="chip-row" role="group" aria-label={t('scope.examples')}>
          {EXAMPLES.map((ex) => (
            <button
              key={ex}
              type="button"
              className="chip"
              disabled={busy}
              onClick={() => {
                setTarget(ex)
                void check(ex)
              }}
            >
              {ex}
            </button>
          ))}
        </div>
        <button type="submit" className="button-primary" disabled={busy}>
          {busy ? t('scope.checking') : t('scope.submit')}
        </button>
      </form>
      <div aria-live="polite" className="scope-result">
        {error !== null && <ErrorView error={error} />}
        {result && (
          <>
            <p className={`scope-verdict ${result.allowed ? 'scope-allowed' : 'scope-refused'}`}>
              <span aria-hidden="true">{result.allowed ? '✓' : '⊘'}</span>
              <span>{result.allowed ? t('scope.allowed') : t('scope.refused')}</span>
            </p>
            <p>{t('scope.target', { target: result.target })}</p>
            <p>{pickByLang(lang, 'reason', result)}</p>
            <p className="muted">
              {result.network
                ? t('scope.network', {
                    cidr: result.network.cidr,
                    interface: result.network.interface,
                    ip: result.network.ip,
                    gateway: result.network.gateway ?? t('common.dash'),
                  })
                : t('scope.noNetwork')}
            </p>
            {result.allowlist.length > 0 && (
              <p className="muted">
                {t('scope.allowlist')} <code>{result.allowlist.join(', ')}</code>
              </p>
            )}
          </>
        )}
      </div>
    </section>
  )
}
