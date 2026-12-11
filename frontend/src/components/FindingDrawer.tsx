import { useEffect, useRef } from 'react'
import type { FindingView } from '../api/types'
import { useT } from '../i18n'
import { SeverityBadge } from './Badges'
import { DeviceTypeLabel } from './DeviceTypeIcon'
import { LanguageToggle } from './LanguageToggle'
import { ExplanationSourceBadge } from './SourceBadge'

/**
 * Right-hand drawer built on a native modal <dialog>: the browser traps focus, makes the
 * background inert and fires `cancel` on Esc. Everything from the scan (evidence, hostname)
 * is untrusted and rendered as text only.
 */
export function FindingDrawer({ view, onClose }: { view: FindingView; onClose: () => void }) {
  const t = useT()
  const ref = useRef<HTMLDialogElement>(null)
  const { finding, device, explanation } = view

  useEffect(() => {
    const dialog = ref.current
    if (dialog && !dialog.open) dialog.showModal()
  }, [])

  const port = finding.port === null ? null : `${finding.protocol ?? 'tcp'}/${finding.port}`
  return (
    // The click handler only adds a mouse shortcut (click on the backdrop); keyboard users have
    // Esc (native `cancel`) and the Close button.
    // eslint-disable-next-line jsx-a11y/click-events-have-key-events, jsx-a11y/no-noninteractive-element-interactions
    <dialog
      ref={ref}
      className="drawer"
      aria-labelledby="drawer-title"
      onCancel={(e) => {
        e.preventDefault()
        onClose()
      }}
      onClick={(e) => {
        // A click on the backdrop lands on the dialog element itself (the panel fills the rest).
        if (e.target === e.currentTarget) onClose()
      }}
    >
      <div className="drawer-panel">
        <div className="drawer-header">
          <h2 id="drawer-title">{explanation.title}</h2>
          <div className="drawer-tools">
            {/* The modal makes the header toggle unreachable; offer RO/EN right here (live check 3). */}
            <LanguageToggle />
            <button type="button" onClick={onClose}>
              {t('drawer.close')}
            </button>
          </div>
        </div>
        <p className="badge-list">
          <SeverityBadge severity={finding.severity} />
          <span>{t('findings.points', { points: finding.points })}</span>
          <ExplanationSourceBadge source={explanation.source} />
        </p>
        <p className="muted">
          {finding.ip} · <DeviceTypeLabel type={device?.device_type ?? 'unknown'} />
          {device?.hostname ? ` · ${device.hostname}` : ''}
          {' · '}
          {port ?? t('common.dash')}
        </p>
        <p>{explanation.summary}</p>
        <h3>{t('drawer.steps')}</h3>
        <ol>
          {explanation.steps.map((s, i) => (
            <li key={i}>{s}</li>
          ))}
        </ol>
        <h3>{t('drawer.evidence')}</h3>
        <pre className="evidence">
          <code>{finding.evidence}</code>
        </pre>
        <p className="muted small">{t('drawer.code', { code: explanation.code })}</p>
        {explanation.references.length > 0 && (
          <>
            <h3>{t('drawer.references')}</h3>
            <ul className="badge-list ref-list">
              {explanation.references.map((r) => (
                <li key={`${r.framework}-${r.id}`} className="badge badge-info">
                  {`${r.framework} ${r.id} — ${r.title}`}
                </li>
              ))}
            </ul>
          </>
        )}
      </div>
    </dialog>
  )
}
