// WCAG 2.1 contrast check for the design tokens in src/styles/tokens.css. No dependencies.
// Text pairs need >= 4.5:1, UI-only pairs (borders, focus ring) >= 3:1. Exits 1 on any failure.
import { readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'

const css = readFileSync(fileURLToPath(new URL('../src/styles/tokens.css', import.meta.url)), 'utf8')
const tokens = {}
for (const [, name, value] of css.matchAll(/--([\w-]+):\s*(#[0-9a-fA-F]{6})\s*;/g)) tokens[name] = value

// [foreground token, background token, minimum ratio]
const TEXT = 4.5
const UI = 3
const pairs = [
  ['color-text', 'color-bg', TEXT],
  ['color-text', 'color-surface', TEXT],
  ['color-text-muted', 'color-bg', TEXT],
  ['color-text-muted', 'color-surface', TEXT],
  ['color-link', 'color-bg', TEXT],
  ['color-link', 'color-surface', TEXT],
  ['color-accent-contrast', 'color-accent', TEXT],
  ['color-accent', 'color-bg', TEXT], // outlined buttons, example-question chips
  ['color-accent', 'color-surface', TEXT],
  ['severity-high-fg', 'color-bg', TEXT], // inline form error text
  ['score-good-fg', 'color-bg', TEXT], // "No problems found" empty state
  ['error-fg', 'error-bg', TEXT], // error panel text and icon
  ['error-fg', 'color-surface', TEXT],
  ['color-banner-text', 'color-banner-bg', TEXT],
  ['color-accent-contrast', 'severity-high-fg', TEXT], // danger button
  ['severity-medium-fg', 'severity-medium-bg', TEXT], // changes-to-check banner
  ['color-border', 'color-bg', UI],
  ['color-border', 'color-surface', UI],
  ['color-focus', 'color-bg', UI],
  ['color-focus', 'color-surface', UI],
]
for (const s of ['high', 'medium', 'low', 'info']) {
  pairs.push([`severity-${s}-fg`, `severity-${s}-bg`, TEXT])
  pairs.push([`severity-${s}-fg`, 'color-bg', TEXT]) // badge border/icon against the page
}
for (const s of ['good', 'attention', 'risk', 'none']) {
  pairs.push([`score-${s}-fg`, `score-${s}-bg`, TEXT])
  pairs.push([`score-${s}-fg`, 'color-bg', TEXT])
  pairs.push([`score-${s}-fg`, 'color-surface', TEXT]) // icon/heading on a card
}

function luminance(hex) {
  const channels = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255)
  const [r, g, b] = channels.map((c) => (c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4))
  return 0.2126 * r + 0.7152 * g + 0.0722 * b
}

function ratio(a, b) {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x)
  return (hi + 0.05) / (lo + 0.05)
}

let failed = 0
console.log('foreground / background'.padEnd(52), 'ratio'.padStart(6), ' min  result')
for (const [fg, bg, min] of pairs) {
  if (!tokens[fg] || !tokens[bg]) {
    console.log(`MISSING TOKEN in pair ${fg} / ${bg}`)
    failed++
    continue
  }
  const r = ratio(tokens[fg], tokens[bg])
  const ok = r >= min
  if (!ok) failed++
  console.log(
    `${fg} ${tokens[fg]} on ${bg} ${tokens[bg]}`.padEnd(52),
    r.toFixed(2).padStart(6),
    String(min).padStart(4),
    ok ? ' ok' : ' FAIL',
  )
}
if (failed > 0) {
  console.error(`\n${failed} pair(s) below the required contrast.`)
  process.exit(1)
}
console.log(`\nAll ${pairs.length} pairs pass.`)
