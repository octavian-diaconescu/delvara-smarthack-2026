import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it } from 'vitest'
import { api } from '../api'
import App from '../App'

function renderAt(path: string) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <App />
    </MemoryRouter>,
  )
}

beforeEach(() => {
  document.documentElement.lang = ''
})

describe('language', () => {
  it('defaults to English and toggles to Romanian, persisting the choice', async () => {
    const user = userEvent.setup()
    renderAt('/settings')
    expect(screen.getByRole('heading', { level: 1, name: 'Settings' })).toBeInTheDocument()
    expect(document.documentElement.lang).toBe('en')
    expect(localStorage.getItem('delvara.lang')).toBeNull()

    await user.click(screen.getByRole('button', { name: 'RO' }))

    expect(screen.getByRole('heading', { level: 1, name: 'Setări' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Istoric' })).toBeInTheDocument()
    expect(document.documentElement.lang).toBe('ro')
    expect(localStorage.getItem('delvara.lang')).toBe('ro')
    expect(screen.getByRole('button', { name: 'RO' })).toHaveAttribute('aria-pressed', 'true')
  })

  it('restores the stored language on load', () => {
    localStorage.setItem('delvara.lang', 'ro')
    renderAt('/')
    expect(screen.getByRole('link', { name: 'Panou' })).toBeInTheDocument()
  })
})

describe('layout', () => {
  it('has a skip link that targets the focusable main landmark', () => {
    renderAt('/')
    const skip = screen.getByRole('link', { name: 'Skip to main content' })
    expect(skip).toHaveAttribute('href', '#main')
    const main = screen.getByRole('main')
    expect(main).toHaveAttribute('id', 'main')
    expect(main).toHaveAttribute('tabindex', '-1')
  })

  it('shows the five pages in the navigation and marks the current one', () => {
    renderAt('/scans')
    const nav = screen.getByRole('navigation', { name: 'Main navigation' })
    const names = within(nav)
      .getAllByRole('link')
      .map((a) => a.textContent)
    expect(names).toEqual(['Dashboard', 'Scans', 'History', 'Settings'])
    expect(within(nav).getByRole('link', { name: 'Scans' })).toHaveAttribute('aria-current', 'page')
    expect(within(nav).getByRole('link', { name: 'Dashboard' })).not.toHaveAttribute('aria-current')
  })

  it('shows the demo-data banner in mocks mode', () => {
    renderAt('/')
    expect(screen.getByText('Demo data (mocks) — not real scan results')).toBeInTheDocument()
  })

  it('moves focus to the new page heading after navigating and updates the title', async () => {
    const user = userEvent.setup()
    renderAt('/')
    await user.click(screen.getByRole('link', { name: 'History' }))
    const h1 = await screen.findByRole('heading', { level: 1, name: 'History' })
    expect(h1).toHaveFocus()
    expect(document.title).toBe('History – Delvara')
  })

  it('renders a not-found page', () => {
    renderAt('/nope')
    expect(screen.getByRole('heading', { level: 1, name: 'Page not found' })).toBeInTheDocument()
  })
})

describe('untrusted text', () => {
  it('renders markup in a file name as literal text', async () => {
    const evil = '<img src=x onerror=alert(1)>.xml'
    const record = await api.uploadScan(new File(['x'], evil, { type: 'text/xml' }))
    const { container } = renderAt(`/scans/${record.id}`)
    await waitFor(() => expect(screen.getByText(`File: ${evil}`)).toBeInTheDocument())
    expect(container.querySelector('img')).toBeNull()
  })
})
