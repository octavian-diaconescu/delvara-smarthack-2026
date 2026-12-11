import { describe, expect, it } from 'vitest'
import { translate } from '../i18n'

describe('translate plurals', () => {
  it('uses one/other in English', () => {
    expect(translate('en', 'history.chipOpened', { n: 1 })).toBe('1 port opened')
    expect(translate('en', 'history.chipOpened', { n: 3 })).toBe('3 ports opened')
    expect(translate('en', 'findings.points', { points: 0 })).toBe('0 points')
  })

  it('uses one/few/other in Romanian', () => {
    expect(translate('ro', 'findings.points', { points: 1 })).toBe('1 punct')
    expect(translate('ro', 'findings.points', { points: 10 })).toBe('10 puncte')
    expect(translate('ro', 'findings.points', { points: 20 })).toBe('20 de puncte')
    expect(translate('ro', 'history.chipNewDevices', { n: 2 })).toBe('2 dispozitive noi')
  })

  it('handles several plurals and plain variables in one string', () => {
    expect(
      translate('en', 'dashboard.meta', { file: 'V1.xml', date: 'today', devices: 1, problems: 6 }),
    ).toBe('V1.xml · today · 1 device · 6 problems found')
    expect(translate('ro', 'history.deleted', { deleted: 8, inbox: 1 })).toBe(
      'Istoric șters. Au fost eliminate 8 scanări și 1 fișier din inbox.',
    )
  })
})
