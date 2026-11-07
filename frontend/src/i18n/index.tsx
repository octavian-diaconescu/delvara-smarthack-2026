import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from 'react'
import type { Lang } from '../api/types'
import { en, type DictKey } from './en'
import { ro } from './ro'

export type { DictKey } from './en'

export const STORAGE_KEY = 'delvara.lang'
export const DEFAULT_LANG: Lang = 'en'
const dictionaries = { en, ro } as const

export type TFunction = (key: DictKey, vars?: Record<string, string | number>) => string

interface LanguageContextValue {
  lang: Lang
  setLang: (lang: Lang) => void
  t: TFunction
}

const LanguageContext = createContext<LanguageContextValue | null>(null)

function readStoredLang(): Lang {
  try {
    const stored = localStorage.getItem(STORAGE_KEY)
    if (stored === 'en' || stored === 'ro') return stored
  } catch {
    /* storage blocked: fall back to the default */
  }
  return DEFAULT_LANG
}

// ICU-style plurals: "{n, plural, one {# device} few {# dispozitive} other {# devices}}".
// The category comes from Intl.PluralRules (Romanian has one / few / other); "#" is the number.
const PLURAL = /\{(\w+), plural,((?:\s*\w+\s*\{[^{}]*\})+)\s*\}/g
const PLURAL_FORM = /(\w+)\s*\{([^{}]*)\}/g
const pluralRules: Partial<Record<Lang, Intl.PluralRules>> = {}

function plural(lang: Lang, n: number, forms: string): string {
  const map = new Map<string, string>()
  for (const [, category, text] of forms.matchAll(PLURAL_FORM)) map.set(category, text)
  const rules = (pluralRules[lang] ??= new Intl.PluralRules(lang))
  const text = map.get(rules.select(n)) ?? map.get('other') ?? ''
  return text.replace(/#/g, String(n))
}

export function translate(lang: Lang, key: DictKey, vars?: Record<string, string | number>): string {
  const text: string = dictionaries[lang][key]
  if (!vars) return text
  return text
    .replace(PLURAL, (match, name: string, forms: string) => {
      const n = vars[name]
      return typeof n === 'number' ? plural(lang, n, forms) : match
    })
    .replace(/\{(\w+)\}/g, (match, name: string) => (name in vars ? String(vars[name]) : match))
}

export function LanguageProvider({ children }: { children: ReactNode }) {
  const [lang, setLangState] = useState<Lang>(readStoredLang)

  useEffect(() => {
    document.documentElement.lang = lang
  }, [lang])

  const value = useMemo<LanguageContextValue>(
    () => ({
      lang,
      setLang: (next) => {
        setLangState(next)
        try {
          localStorage.setItem(STORAGE_KEY, next)
        } catch {
          /* storage blocked: the choice lasts for this session only */
        }
      },
      t: (key, vars) => translate(lang, key, vars),
    }),
    [lang],
  )

  return <LanguageContext.Provider value={value}>{children}</LanguageContext.Provider>
}

function useLanguageContext(): LanguageContextValue {
  const ctx = useContext(LanguageContext)
  if (!ctx) throw new Error('useT/useLang must be used inside <LanguageProvider>')
  return ctx
}

export const useT = (): TFunction => useLanguageContext().t
export const useLang = (): { lang: Lang; setLang: (lang: Lang) => void } => {
  const { lang, setLang } = useLanguageContext()
  return { lang, setLang }
}

/**
 * Pick `<base>_en` / `<base>_ro` from an API object by language, e.g.
 * pickByLang('ro', 'message', alert) -> alert.message_ro. Falls back to the other language.
 */
export function pickByLang<K extends string>(
  lang: Lang,
  base: K,
  obj: Partial<Record<`${K}_en` | `${K}_ro`, string | null | undefined>>,
): string {
  const en = obj[`${base}_en` as `${K}_en`]
  const ro = obj[`${base}_ro` as `${K}_ro`]
  return (lang === 'ro' ? (ro ?? en) : (en ?? ro)) ?? ''
}
