import { useEffect, type ReactNode } from 'react'
import { useT } from '../i18n'

/**
 * Wrapper every page uses: renders the single <h1> (focus target after navigation, see Layout)
 * and keeps document.title in sync. The h1 renders immediately, even while data is loading.
 */
export function Page({ title, children }: { title: string; children?: ReactNode }) {
  const t = useT()
  const appName = t('app.name')
  useEffect(() => {
    document.title = `${title} – ${appName}`
  }, [title, appName])
  return (
    <>
      <h1 tabIndex={-1}>{title}</h1>
      {children}
    </>
  )
}
