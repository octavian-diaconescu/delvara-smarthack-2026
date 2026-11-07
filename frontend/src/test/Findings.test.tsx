import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, useLocation } from 'react-router-dom'
import { beforeEach, describe, expect, it } from 'vitest'
import { api } from '../api'
import { __injectMockScan, __resetMocks } from '../api/mockClient'
import type { AnalysisResult } from '../api/types'
import App from '../App'

const BANNER = '<img src=x onerror=alert(1)>'

function Probe() {
  const loc = useLocation()
  return <output data-testid="loc">{loc.pathname + loc.search}</output>
}

function renderAt(path: string) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <App />
      <Probe />
    </MemoryRouter>,
  )
}

beforeEach(() => {
  __resetMocks()
})

describe('findings list', () => {
  it('groups findings by device, highest total first, with severity word and points', async () => {
    renderAt('/scans/3')
    await screen.findByRole('heading', { level: 2, name: 'Findings' })
    const views = await api.findings(3, 'en')
    const totals = new Map<string, number>()
    for (const v of views) totals.set(v.finding.ip, (totals.get(v.finding.ip) ?? 0) + v.finding.points)
    const expected = [...totals.entries()].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0], undefined, { numeric: true }))

    const groups = await screen.findAllByRole('heading', { level: 3 })
    expect(groups.length).toBe(expected.length)
    expect(groups[0]).toHaveTextContent(expected[0][0])
    expect(groups.map((g) => g.textContent)).toEqual(expect.arrayContaining(expected.map(([ip]) => expect.stringContaining(ip))))

    const first = groups[0].closest('section')!
    const rows = within(first).getAllByRole('button')
    expect(rows[0]).toHaveTextContent(/High|Medium|Low|Info/)
    expect(rows[0]).toHaveTextContent(/\d+ points/)
    expect(rows[0]).toHaveTextContent(/tcp\/\d+/)
  })

  it('shows a positive empty state when nothing was found', async () => {
    const id = __injectMockScan({
      file: 'clean.xml',
      ok: true,
      error: null,
      devices: [],
      findings: [],
      score: 100,
      scan_started: null,
      nmap_args: null,
      analyzer_version: 'test',
    })
    renderAt(`/scans/${id}`)
    expect(await screen.findByText('No problems found in this scan.')).toBeInTheDocument()
  })
})

describe('finding drawer', () => {
  it('opens with explanation, numbered steps and evidence; closes with Esc or Close and returns focus', async () => {
    const user = userEvent.setup()
    renderAt('/scans/3')
    const [opener] = await screen.findAllByRole('button', { name: /points/ })
    await user.click(opener)

    const dialog = await screen.findByRole('dialog')
    expect(dialog).toHaveAttribute('aria-labelledby', 'drawer-title')
    expect(within(dialog).getByRole('heading', { level: 2 })).toBeInTheDocument()
    expect(dialog.querySelectorAll('ol li').length).toBeGreaterThan(0)
    expect(within(dialog).getByText('What the scan saw')).toBeInTheDocument()
    expect(within(dialog).getByText('Template')).toBeInTheDocument()
    expect(screen.getByTestId('loc').textContent).toMatch(/^\/scans\/3\?finding=/)

    await user.keyboard('{Escape}')
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
    expect(screen.getByTestId('loc').textContent).toBe('/scans/3')
    expect(opener).toHaveFocus()

    await user.click(opener)
    await user.click(await screen.findByRole('button', { name: 'Close' }))
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
    expect(opener).toHaveFocus()
  })

  it('opens from a deep link', async () => {
    renderAt('/scans/3?finding=' + encodeURIComponent('192.168.1.30|3389|RDP_EXPOSED'))
    const dialog = await screen.findByRole('dialog')
    expect(within(dialog).getByRole('heading', { level: 2, name: 'Rdp exposed' })).toBeInTheDocument()
  })

  it('switches the explanation to Romanian without closing the drawer', async () => {
    const user = userEvent.setup()
    renderAt('/scans/3?finding=' + encodeURIComponent('192.168.1.30|3389|RDP_EXPOSED'))
    const dialog = await screen.findByRole('dialog')
    expect(within(dialog).getByText(/Placeholder explanation/)).toBeInTheDocument()
    // The modal makes the header inert, so the drawer has its own RO/EN toggle.
    await user.click(within(dialog).getByRole('button', { name: 'RO' }))
    expect(await screen.findByText(/Explicație provizorie/)).toBeInTheDocument()
    expect(screen.getByRole('dialog')).toBe(dialog)
    expect(within(dialog).getByText(/Pas provizoriu/)).toBeInTheDocument()
    expect(within(dialog).getByRole('button', { name: 'Închide' })).toBeInTheDocument()
  })

  it('renders untrusted evidence and hostnames as text, never HTML', async () => {
    const user = userEvent.setup()
    const result: AnalysisResult = {
      file: 'xss.xml',
      ok: true,
      error: null,
      devices: [
        {
          ip: '192.168.1.99',
          mac_masked: null,
          vendor: null,
          hostname: BANNER,
          device_type: 'unknown',
          ports: [],
          status: 'up',
        },
      ],
      findings: [
        {
          file: 'xss.xml',
          ip: '192.168.1.99',
          port: 23,
          code: 'TELNET_OPEN',
          severity: 'high',
          points: 30,
          evidence: BANNER,
          protocol: 'tcp',
        },
      ],
      score: 70,
      scan_started: null,
      nmap_args: null,
      analyzer_version: 'test',
    }
    const id = __injectMockScan(result)
    renderAt(`/scans/${id}`)
    await user.click(await screen.findByRole('button', { name: /points/ }))
    const dialog = await screen.findByRole('dialog')
    expect(within(dialog).getAllByText(BANNER, { exact: false }).length).toBeGreaterThan(0)
    expect(within(dialog).getByText(BANNER, { selector: 'code' })).toBeInTheDocument()
    expect(document.querySelector('img')).toBeNull()
  })
})

describe('ask about this scan', () => {
  it('validates an empty question', async () => {
    const user = userEvent.setup()
    renderAt('/scans/3')
    await user.click(await screen.findByRole('button', { name: 'Ask' }))
    expect(screen.getByRole('alert')).toHaveTextContent('Type a question first.')
  })

  it('answers a grounded question with evidence', async () => {
    const user = userEvent.setup()
    renderAt('/scans/3')
    await user.click(await screen.findByRole('button', { name: 'Which device should I fix first?' }))
    expect(screen.getByLabelText('Your question')).toHaveValue('Which device should I fix first?')
    await user.click(screen.getByRole('button', { name: 'Ask' }))
    expect(await screen.findByText('Based on this scan')).toBeInTheDocument()
    expect(screen.getByText('From the scan rules')).toBeInTheDocument()
    expect(screen.getByText('192.168.1.30 RDP_EXPOSED', { selector: 'code' })).toBeInTheDocument()
  })

  it('shows a distinct state when the scan cannot answer', async () => {
    const user = userEvent.setup()
    renderAt('/scans/3')
    await user.type(await screen.findByLabelText('Your question'), 'What is the weather?')
    expect(screen.getByText('480 characters left')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Ask' }))
    expect(await screen.findByRole('heading', { name: 'The scan cannot answer this' })).toBeInTheDocument()
    expect(screen.queryByText('Based on this scan')).toBeNull()
  })
})

describe('report button', () => {
  it('is not a link with demo data and explains why', async () => {
    renderAt('/scans/3')
    expect(await screen.findByText(/The report needs the Delvara server/)).toBeInTheDocument()
    expect(screen.queryByRole('link', { name: /Download report/ })).toBeNull()
  })
})

describe('dashboard link', () => {
  it('"See details" points into the drawer of the first fix', async () => {
    await api.deleteHistory()
    const { id } = await api.uploadScan(new File(['<x/>'], 'V3_small_office.xml'))
    renderAt('/')
    const link = await screen.findByRole('link', { name: 'See details' })
    expect(decodeURIComponent(link.getAttribute('href')!)).toBe(`/scans/${id}?finding=192.168.1.30|3389|RDP_EXPOSED`)
    expect(screen.getByRole('link', { name: "See this device's problems" })).toHaveAttribute(
      'href',
      `/scans/${id}#device-192-168-1-30`,
    )
  })
})
