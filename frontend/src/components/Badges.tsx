import type { Severity } from '../api/types'
import { useT, type DictKey } from '../i18n'

// Severity and score are always icon + word + colour: the word carries the meaning,
// the glyph is decorative (aria-hidden) and the colour is reinforcement only.

const SEVERITY_ICON: Record<Severity, string> = { high: '▲', medium: '◆', low: '●', info: 'ℹ' }

export function SeverityBadge({ severity, count }: { severity: Severity; count?: number }) {
  const t = useT()
  return (
    <span className={`badge badge-${severity}`}>
      <span aria-hidden="true">{SEVERITY_ICON[severity]}</span>
      <span>{t(`severity.${severity}` as DictKey)}</span>
      {count !== undefined && <span>×{count}</span>}
    </span>
  )
}

export type ScoreBand = 'good' | 'attention' | 'risk' | 'none'

/** good >= 80, needs attention 50-79, at risk < 50 (assumption from docs/plans/03-product.md). */
export function scoreBand(score: number | null): ScoreBand {
  if (score === null) return 'none'
  if (score >= 80) return 'good'
  if (score >= 50) return 'attention'
  return 'risk'
}

const SCORE_ICON: Record<ScoreBand, string> = { good: '✓', attention: '!', risk: '✕', none: '–' }

export function ScoreBadge({ score }: { score: number | null }) {
  const t = useT()
  const band = scoreBand(score)
  return (
    <span className={`badge badge-${band}`}>
      <span aria-hidden="true">{SCORE_ICON[band]}</span>
      <span>{t(`score.${band}`)}</span>
    </span>
  )
}
