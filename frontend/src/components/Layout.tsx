import { useEffect, useRef } from 'react'
import { NavLink, Outlet, useLocation } from 'react-router-dom'
import { api } from '../api'
import { useT, type DictKey } from '../i18n'
import { LanguageToggle } from './LanguageToggle'

export const NAV_ITEMS: { to: string; key: DictKey; end?: boolean }[] = [
  { to: '/', key: 'nav.dashboard', end: true },
  { to: '/scans', key: 'nav.scans' },
  { to: '/history', key: 'nav.history' },
  { to: '/settings', key: 'nav.settings' },
]

export function Layout() {
  const t = useT()
  const { pathname } = useLocation()
  const mainRef = useRef<HTMLElement>(null)
  const firstRender = useRef(true)

  // After a client-side navigation move focus to the page <h1> (or <main>) so keyboard and
  // screen-reader users land at the new content. Not on the initial page load.
  useEffect(() => {
    if (firstRender.current) {
      firstRender.current = false
      return
    }
    const target = mainRef.current?.querySelector<HTMLElement>('h1') ?? mainRef.current
    target?.focus()
  }, [pathname])

  return (
    <>
      <a className="skip-link" href="#main">
        {t('skip.link')}
      </a>
      {api.isMock && <div className="mock-banner">{t('banner.mocks')}</div>}
      <header className="site-header">
        <span className="app-name">{t('app.name')}</span>
        <nav className="site-nav" aria-label={t('nav.label')}>
          <ul>
            {NAV_ITEMS.map((item) => (
              <li key={item.to}>
                <NavLink to={item.to} end={item.end}>
                  {t(item.key)}
                </NavLink>
              </li>
            ))}
          </ul>
        </nav>
        <LanguageToggle />
      </header>
      <main id="main" tabIndex={-1} ref={mainRef}>
        <Outlet />
      </main>
    </>
  )
}
