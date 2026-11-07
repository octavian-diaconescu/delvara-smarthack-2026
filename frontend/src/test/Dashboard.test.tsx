import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it } from 'vitest'
import { api } from '../api'
import { __resetMocks } from '../api/mockClient'
import App from '../App'

function renderDashboard() {
  return render(
    <MemoryRouter initialEntries={['/']}>
      <App />
    </MemoryRouter>,
  )
}

async function uploadV3() {
  await api.deleteHistory()
  return api.uploadScan(new File(['<x/>'], 'V3_small_office.xml'))
}

beforeEach(() => {
  __resetMocks()
})

describe('dashboard', () => {
  it('skips a failed newest scan with a notice and shows the latest successful one', async () => {
    renderDashboard()
    expect(await screen.findByText(/could not be analysed\. Showing the latest scan that worked/)).toBeInTheDocument()
    expect(screen.getByText('100')).toBeInTheDocument()
    expect(screen.getByText('Good')).toBeInTheDocument()
    expect(screen.getByRole('heading', { level: 2, name: /No risky devices found/ })).toBeInTheDocument()
    expect(screen.getByText('Nothing to fix right now.')).toBeInTheDocument()
  })

  it('answers "most dangerous device and what to do first" for V3', async () => {
    const user = userEvent.setup()
    await uploadV3()
    const priority = await api.priority((await api.listScans())[0].id, 'en')
    renderDashboard()

    const danger = (await screen.findByRole('heading', { level: 2, name: 'Most dangerous device' })).closest('section')!
    expect(screen.getByText('45')).toBeInTheDocument()
    expect(screen.getByText('At risk')).toBeInTheDocument()
    expect(within(danger).getByText('192.168.1.30')).toBeInTheDocument()
    expect(within(danger).getByText('Windows PC')).toBeInTheDocument()
    expect(within(danger).getByText(/^Why: /)).toBeInTheDocument()

    const fix = screen.getByRole('heading', { level: 2, name: 'Do this first' }).closest('section')!
    expect(within(fix).getByText(/^1\. /)).toBeInTheDocument()
    expect(within(fix).getByText('Rdp exposed')).toBeInTheDocument()
    const toggle = within(fix).getByRole('button', { name: 'See all steps' })
    expect(toggle).toHaveAttribute('aria-expanded', 'false')
    await user.click(toggle)
    expect(within(fix).getByRole('button', { name: 'Hide steps' })).toHaveAttribute('aria-expanded', 'true')
    expect(within(fix).getByRole('list')).toBeVisible()

    const table = screen.getByRole('table', { name: /Devices in the latest scan/ })
    const firstRow = within(table).getAllByRole('row')[1]
    expect(within(firstRow).getByRole('rowheader')).toHaveTextContent(priority.ranking[0].ip)
    expect(priority.ranking[0].ip).toBe('192.168.1.30')
  })

  it('switches the card headings to Romanian', async () => {
    const user = userEvent.setup()
    await uploadV3()
    renderDashboard()
    await screen.findByRole('heading', { level: 2, name: 'Most dangerous device' })
    await user.click(screen.getByRole('button', { name: 'RO' }))
    expect(await screen.findByRole('heading', { level: 2, name: 'Cel mai periculos dispozitiv' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { level: 2, name: 'Fă asta mai întâi' })).toBeInTheDocument()
    expect(screen.getByText('În pericol')).toBeInTheDocument()
  })

  it('shows the empty state when there is no history', async () => {
    await api.deleteHistory()
    renderDashboard()
    expect(await screen.findByText('No scans yet')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Go to Scans' })).toHaveAttribute('href', '/scans')
  })
})
