import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, useLocation } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { api } from '../api'
import { __resetMocks } from '../api/mockClient'
import App from '../App'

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
afterEach(() => {
  vi.restoreAllMocks()
})

describe('failed scan error view', () => {
  it('explains a broken file and hides findings, Q&A and report', async () => {
    renderAt('/scans/8')
    expect(await screen.findByRole('heading', { level: 2, name: 'This file could not be analysed' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('Scan 8')
    expect(screen.getAllByText('V7_broken.xml').length).toBeGreaterThan(0)
    expect(
      screen.getByText('Your other scans were not affected — the other files were still analysed.'),
    ).toBeInTheDocument()
    expect(screen.getByText('What you can do')).toBeInTheDocument()
    const details = screen.getByText('Technical details').closest('details') as HTMLElement
    expect(within(details).getByText(/XML parse error: unclosed token: line 23, column 87/)).toBeInTheDocument()
    expect(screen.queryByRole('heading', { name: 'Findings' })).not.toBeInTheDocument()
    expect(screen.queryByText('Ask about this scan')).not.toBeInTheDocument()
    expect(screen.queryByText(/Download report/)).not.toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Upload another file' })).toHaveAttribute('href', '/scans')
    expect(screen.getByRole('link', { name: 'Go to dashboard' })).toHaveAttribute('href', '/')
  })

  it('upload of a broken file lands on the error view and the app keeps working', async () => {
    const user = userEvent.setup()
    renderAt('/scans')
    await screen.findByRole('heading', { level: 2, name: 'Upload a scan' })
    await user.upload(screen.getByLabelText('nmap XML file'), new File(['<nmaprun'], 'V7_broken.xml', { type: 'text/xml' }))
    await user.click(screen.getByRole('button', { name: 'Upload and analyse' }))
    expect(await screen.findByRole('heading', { level: 2, name: 'This file could not be analysed' })).toBeInTheDocument()
    await user.click(within(screen.getByRole('navigation')).getByRole('link', { name: 'Dashboard' }))
    expect(await screen.findByRole('heading', { level: 2, name: 'Devices' })).toBeInTheDocument()
    expect(screen.getByRole('region', { name: 'Security score' })).toBeInTheDocument()
    expect(screen.queryByText('Something went wrong')).not.toBeInTheDocument()
  })

  it('shows a too-large upload as an inline bilingual error and keeps the form usable', async () => {
    const user = userEvent.setup()
    renderAt('/scans')
    await screen.findByRole('heading', { level: 2, name: 'Upload a scan' })
    const big = new File(['x'], 'huge.xml', { type: 'text/xml' })
    Object.defineProperty(big, 'size', { value: 11 * 1024 * 1024 })
    await user.upload(screen.getByLabelText('nmap XML file'), big)
    await user.click(screen.getByRole('button', { name: 'Upload and analyse' }))
    expect(await screen.findByText(/larger than the .* MB limit/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Upload and analyse' })).toBeEnabled()
    expect(screen.getByTestId('loc')).toHaveTextContent('/scans')
  })
})

describe('scan not found', () => {
  it.each(['/scans/999', '/scans/abc'])('%s shows the friendly state', async (path) => {
    renderAt(path)
    expect(await screen.findByRole('heading', { level: 2, name: 'Scan not found' })).toBeInTheDocument()
    expect(screen.queryByText('Something went wrong')).not.toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Go to Scans' })).toHaveAttribute('href', '/scans')
    expect(screen.getByRole('link', { name: 'Go to dashboard' })).toHaveAttribute('href', '/')
  })
})

describe('scope check on settings', () => {
  async function submit(user: ReturnType<typeof userEvent.setup>, value: string) {
    await screen.findByRole('heading', { level: 2, name: 'Check a scan target' })
    await user.clear(screen.getByLabelText('Address or subnet'))
    await user.type(screen.getByLabelText('Address or subnet'), value)
    await user.click(screen.getByRole('button', { name: 'Check' }))
  }

  it('refuses 8.8.8.8, follows the language without a new request, and allows a LAN address', async () => {
    const user = userEvent.setup()
    const spy = vi.spyOn(api, 'scopeCheck')
    renderAt('/settings')
    await submit(user, '8.8.8.8')
    expect(await screen.findByText('Refused')).toBeInTheDocument()
    expect(screen.getByText(/public address on the internet/)).toBeInTheDocument()
    expect(screen.getByText(/Your network: 192\.168\.1\.0\/24 on wlan0/)).toBeInTheDocument()
    expect(spy).toHaveBeenCalledTimes(1)

    await user.selectOptions(screen.getByLabelText('Interface language'), 'ro')
    expect(await screen.findByText('Refuzat')).toBeInTheDocument()
    expect(screen.getByText(/adresă publică de pe internet/)).toBeInTheDocument()
    expect(spy).toHaveBeenCalledTimes(1)

    await user.selectOptions(screen.getByLabelText('Limba interfeței'), 'en')
    await submit(user, '192.168.1.10')
    expect(await screen.findByText('Allowed')).toBeInTheDocument()
    expect(spy).toHaveBeenCalledTimes(2)
  })

  it('validates empty input and supports the example chips', async () => {
    const user = userEvent.setup()
    const spy = vi.spyOn(api, 'scopeCheck')
    renderAt('/settings')
    await screen.findByRole('heading', { level: 2, name: 'Check a scan target' })
    await user.click(screen.getByRole('button', { name: 'Check' }))
    expect(screen.getByText('Type an address or subnet first.')).toBeInTheDocument()
    expect(spy).not.toHaveBeenCalled()
    await user.click(screen.getByRole('button', { name: '192.168.1.0/24' }))
    expect(await screen.findByText('Allowed')).toBeInTheDocument()
    expect(screen.getByLabelText('Address or subnet')).toHaveValue('192.168.1.0/24')
  })
})

describe('inbox import', () => {
  it('shows the empty state with the command', async () => {
    renderAt('/scans')
    await screen.findByRole('heading', { level: 2, name: 'Import a live scan' })
    const code = await screen.findByText('delvara scan --confirm')
    expect(code.tagName).toBe('CODE')
    expect(code.parentElement).toHaveTextContent(
      'No scan files are waiting. Run delvara scan --confirm on this computer; its result appears here.',
    )
  })

  it('imports a listed file and opens the new scan', async () => {
    const user = userEvent.setup()
    vi.spyOn(api, 'inbox').mockResolvedValue([{ name: 'live-1.xml', size: 2048, modified: '2026-11-03T10:00:00Z' }])
    const record = await api.getScan(2)
    const spy = vi.spyOn(api, 'importInbox').mockResolvedValue({ ...record, id: 2 })
    renderAt('/scans')
    await user.click(await screen.findByRole('button', { name: 'Import live-1.xml' }))
    await waitFor(() => expect(screen.getByTestId('loc')).toHaveTextContent('/scans/2'))
    expect(spy).toHaveBeenCalledWith('live-1.xml')
  })
})
