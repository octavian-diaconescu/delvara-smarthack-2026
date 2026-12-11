import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, useLocation } from 'react-router-dom'
import { beforeEach, describe, expect, it } from 'vitest'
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

const before = () => screen.getByLabelText('Before') as HTMLSelectElement
const after = () => screen.getByLabelText('After') as HTMLSelectElement

async function ready() {
  await screen.findByRole('heading', { level: 2, name: 'Compare two scans' })
  await screen.findByText(/^Score \d+ → \d+$/)
}

beforeEach(() => {
  __resetMocks()
})

describe('history page', () => {
  it('has the sections in order', async () => {
    renderAt('/history')
    await ready()
    const names = screen.getAllByRole('heading', { level: 2 }).map((h) => h.textContent)
    expect(names).toEqual(['Score trend', 'Compare two scans', 'All scans', 'Delete my history'])
  })

  it('compares V6a -> V6b by default', async () => {
    renderAt('/history')
    await ready()
    expect(before().value).toBe('6')
    expect(after().value).toBe('7')
    expect(screen.getByText('Score 60 → 100')).toBeInTheDocument()
    expect(screen.getByText('Improved by 40')).toBeInTheDocument()
    expect(screen.getByText('3 problems fixed')).toBeInTheDocument()
    expect(screen.getByText('0 new problems')).toBeInTheDocument()

    const closed = screen.getByRole('heading', { level: 3, name: 'Ports closed' }).closest('section')!
    expect(within(closed).getByText(/192\.168\.1\.1 · tcp\/80/)).toBeInTheDocument()
    expect(within(closed).getByText(/192\.168\.1\.1 · udp\/1900/)).toBeInTheDocument()
    expect(within(closed).getByText(/192\.168\.1\.30 · tcp\/23/)).toBeInTheDocument()
    const opened = screen.getByRole('heading', { level: 3, name: 'Ports opened' }).closest('section')!
    expect(within(opened).getByText(/192\.168\.1\.1 · tcp\/443/)).toBeInTheDocument()

    const banner = screen.getByRole('heading', { level: 3, name: /Changes to check/ }).closest('[role="status"]')!
    expect(within(banner as HTMLElement).getByText('New open port')).toBeInTheDocument()
    expect(screen.getByText('Devices are matched by IP address.')).toBeInTheDocument()
    expect(screen.getByTestId('loc')).toHaveTextContent('/history')
  })

  it('compares V1 with V2 and localises the alerts', async () => {
    const user = userEvent.setup()
    renderAt('/history')
    await ready()
    await user.selectOptions(before(), '1')
    await user.selectOptions(after(), '2')
    await waitFor(() => expect(screen.getByTestId('loc')).toHaveTextContent('?before=1&after=2'))
    const added = (await screen.findByRole('heading', { level: 3, name: 'New devices' })).closest('section')!
    for (const ip of ['192.168.1.40', '192.168.1.41', '192.168.1.50']) {
      expect(within(added).getByText(ip)).toBeInTheDocument()
    }
    const gone = screen.getByRole('heading', { level: 3, name: 'Devices no longer seen' }).closest('section')!
    expect(within(gone).getByText('192.168.1.20')).toBeInTheDocument()
    expect(within(gone).getByText('192.168.1.35')).toBeInTheDocument()

    const banner = screen.getByRole('heading', { level: 3, name: /Changes to check/ }).closest('[role="status"]') as HTMLElement
    expect(within(banner).getByText(/New device on the network: 192\.168\.1\.40/)).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'RO' }))
    expect(await within(banner).findByText(/Dispozitiv nou în rețea: 192\.168\.1\.40/)).toBeInTheDocument()
  })

  it('reads the selection from the URL and swaps', async () => {
    const user = userEvent.setup()
    renderAt('/history?before=2&after=1')
    await screen.findByText(/^Score \d+ → \d+$/)
    expect(before().value).toBe('2')
    expect(after().value).toBe('1')
    await user.click(screen.getByRole('button', { name: 'Swap' }))
    await waitFor(() => expect(screen.getByTestId('loc')).toHaveTextContent('?before=1&after=2'))
  })

  it('shows a note and no diff for the same scan or a failed scan', async () => {
    const user = userEvent.setup()
    renderAt('/history')
    await ready()
    await user.selectOptions(before(), '7')
    expect(screen.getByText('Pick two different scans to compare.')).toBeInTheDocument()
    expect(screen.queryByText(/^Score \d+ → \d+$/)).not.toBeInTheDocument()
    await user.selectOptions(after(), '8')
    expect(screen.getByText(/could not be analysed, so it cannot be compared/)).toBeInTheDocument()
    expect(screen.queryByText(/^Score \d+ → \d+$/)).not.toBeInTheDocument()
  })

  it('shows the trend as text with the failed scan as Error', async () => {
    renderAt('/history')
    await ready()
    const text = screen.getByTestId('trend-text')
    // Visual line with arrows (aria-hidden) + a spoken line for screen readers ("…, then Error").
    const seq = within(text).getByText(/^Scores, oldest to newest:.*→ Error$/)
    expect(seq).toHaveAttribute('aria-hidden', 'true')
    expect(seq).toHaveTextContent('60')
    expect(seq).toHaveTextContent('100')
    const spoken = within(text).getByText(/^Scores, oldest to newest:.*, then 60, then 100, then Error$/)
    expect(spoken).toHaveClass('visually-hidden')
    expect(within(text).getAllByText('Error').length).toBeGreaterThan(0)
    expect(document.querySelector('svg.trend-chart')).toHaveAttribute('aria-hidden', 'true')
  })

  it('deletes the history only after confirmation', async () => {
    const user = userEvent.setup()
    renderAt('/history')
    await ready()
    const trigger = screen.getByRole('button', { name: 'Delete my history…' })

    await user.click(trigger)
    const dialog = await screen.findByRole('dialog', { name: 'Delete all history?' })
    expect(within(dialog).getByRole('button', { name: 'Cancel' })).toHaveFocus()
    await user.keyboard('{Escape}')
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(trigger).toHaveFocus()
    expect(await api.listScans()).toHaveLength(8)

    await user.click(trigger)
    await user.click(await screen.findByRole('button', { name: 'Cancel' }))
    expect(await api.listScans()).toHaveLength(8)

    await user.click(trigger)
    await user.click(await screen.findByRole('button', { name: 'Delete everything' }))
    expect(await screen.findByText('History deleted: 8 scans and 0 inbox files removed.')).toBeInTheDocument()
    expect(await screen.findByText('Import at least two scans to compare them.')).toBeInTheDocument()
    expect(screen.getAllByText('No history yet.').length).toBeGreaterThan(0)
    expect(screen.queryByRole('table')).not.toBeInTheDocument()
    expect(await api.listScans()).toHaveLength(0)
  })

  it('leaves the dashboard empty after deleting', async () => {
    await api.deleteHistory()
    renderAt('/')
    expect(await screen.findByText('No scans yet')).toBeInTheDocument()
  })
})
