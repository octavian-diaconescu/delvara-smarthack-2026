import { useT } from '../i18n'

/** Where an explanation came from. Icon is decorative; the word carries the meaning. */
export function ExplanationSourceBadge({ source }: { source: 'template' | 'llm' }) {
  const t = useT()
  return source === 'llm' ? (
    <span className="badge badge-low">
      <span aria-hidden="true">✦</span>
      <span>{t('source.llm')}</span>
    </span>
  ) : (
    <span className="badge badge-info">
      <span aria-hidden="true">▤</span>
      <span>{t('source.template')}</span>
    </span>
  )
}
