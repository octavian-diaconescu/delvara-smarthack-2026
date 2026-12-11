import { describe, expect, it } from 'vitest'
import { ApiError } from '../api/client'
import { createMockClient } from '../api/mockClient'

describe('mock client', () => {
  it('pre-loads the 8 mock scans, newest first', async () => {
    const client = createMockClient()
    const scans = await client.listScans()
    expect(scans.map((s) => s.id)).toEqual([8, 7, 6, 5, 4, 3, 2, 1])
    const byId = Object.fromEntries(scans.map((s) => [s.id, s]))
    expect(byId[6].file).toBe('V6a_before.xml')
    expect(byId[7].file).toBe('V6b_after.xml')
    expect(byId[8].ok).toBe(false)
  })

  it('diffs V6a (id 6) against V6b (id 7): 3 resolved findings, score 60 -> 100', async () => {
    const diff = await createMockClient().diff(7, 6)
    expect(diff.resolved_findings).toHaveLength(3)
    expect(diff.new_findings).toHaveLength(0)
    expect(diff.score_prev).toBe(60)
    expect(diff.score_curr).toBe(100)
    // default "against" is the previous record
    expect((await createMockClient().diff(7)).prev_scan_id).toBe(6)
  })

  it('appends uploads with a new id and rejects diff on the first scan', async () => {
    const client = createMockClient()
    const record = await client.uploadScan(new File(['x'], 'V3_small_office.xml'))
    expect(record.id).toBe(9)
    expect(record.result.score).toBe(45)
    await expect(client.diff(1)).rejects.toBeInstanceOf(ApiError)
  })

  it('ranks devices by summed points and refuses out-of-scope targets', async () => {
    const client = createMockClient()
    const priority = await client.priority(3, 'en')
    const points = priority.ranking.map((r) => r.risk_points)
    expect(points).toEqual([...points].sort((a, b) => b - a))
    expect(priority.most_dangerous?.rank).toBe(1)
    expect((await client.scopeCheck('192.168.1.30')).allowed).toBe(true)
    const refused = await client.scopeCheck('8.8.8.8')
    expect(refused.allowed).toBe(false)
    expect(refused.network?.cidr).toBe('192.168.1.0/24')
  })

  it('deleteHistory clears everything', async () => {
    const client = createMockClient()
    expect((await client.deleteHistory()).deleted).toBe(8)
    expect(await client.listScans()).toEqual([])
  })
})
