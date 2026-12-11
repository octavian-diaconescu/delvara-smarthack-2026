import { Link } from 'react-router-dom'
import { ApiError } from '../api'
import { pickByLang, useLang, useT } from '../i18n'
import type { ApiState } from '../api/useApi'

export function Loading() {
  const t = useT()
  return (
    <p role="status" className="muted">
      {t('common.loading')}
    </p>
  )
}

export function ErrorView({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  const t = useT()
  const { lang } = useLang()
  const text = error instanceof ApiError ? pickByLang(lang, 'message', error) : t('common.errorUnknown')
  return (
    <div role="alert" className="error-box">
      <strong>{t('common.errorTitle')}</strong>
      <p>{text}</p>
      {onRetry && (
        <button type="button" onClick={onRetry}>
          {t('common.retry')}
        </button>
      )}
    </div>
  )
}

export function EmptyState({
  title,
  body,
  linkTo,
  linkLabel,
}: {
  title?: string
  body: string
  linkTo?: string
  linkLabel?: string
}) {
  return (
    <div className="card">
      {title && <h2>{title}</h2>}
      <p>{body}</p>
      {linkTo && linkLabel && (
        <Link className="button button-primary" to={linkTo}>
          {linkLabel}
        </Link>
      )}
    </div>
  )
}

/** Renders loading / error, or `children(data)` once loaded. Empty handling stays with the caller. */
export function Loaded<T>({ state, children }: { state: ApiState<T>; children: (data: T) => React.ReactNode }) {
  if (state.loading && state.data === null) return <Loading />
  if (state.error !== null || state.data === null) return <ErrorView error={state.error} onRetry={state.reload} />
  return <>{children(state.data)}</>
}
