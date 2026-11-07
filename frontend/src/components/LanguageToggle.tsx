import type { Lang } from '../api/types'
import { useLang, useT } from '../i18n'

const OPTIONS: { lang: Lang; label: string }[] = [
  { lang: 'ro', label: 'RO' },
  { lang: 'en', label: 'EN' },
]

export function LanguageToggle() {
  const t = useT()
  const { lang, setLang } = useLang()
  return (
    <div className="lang-toggle" role="group" aria-label={t('lang.label')}>
      {OPTIONS.map((o) => (
        <button key={o.lang} type="button" lang={o.lang} aria-pressed={lang === o.lang} onClick={() => setLang(o.lang)}>
          {o.label}
        </button>
      ))}
    </div>
  )
}
