import { useId, useState, type FormEvent } from 'react'
import { api } from '../api'
import type { Answer } from '../api/types'
import { useLang, useT } from '../i18n'
import { ErrorView } from './StateViews'

const MAX = 500

/** FR-12: free-text question answered from the scan data only. */
export function AskBox({ scanId }: { scanId: number }) {
  const t = useT()
  const { lang } = useLang()
  const id = useId()
  const [question, setQuestion] = useState('')
  const [invalid, setInvalid] = useState(false)
  const [busy, setBusy] = useState(false)
  const [answer, setAnswer] = useState<Answer | null>(null)
  const [error, setError] = useState<unknown>(null)

  async function submit(e: FormEvent) {
    e.preventDefault()
    const q = question.trim()
    if (q === '') {
      setInvalid(true)
      return
    }
    setInvalid(false)
    setBusy(true)
    setError(null)
    try {
      setAnswer(await api.ask(scanId, q, lang))
    } catch (err) {
      setAnswer(null)
      setError(err)
    } finally {
      setBusy(false)
    }
  }

  const examples = [t('ask.example1'), t('ask.example2')]
  return (
    <>
      <h2>{t('ask.title')}</h2>
      <form className="ask-form" onSubmit={submit} noValidate>
        <label htmlFor={`${id}-q`}>{t('ask.label')}</label>
        <textarea
          id={`${id}-q`}
          rows={3}
          maxLength={MAX}
          value={question}
          aria-invalid={invalid}
          aria-describedby={`${id}-count${invalid ? ` ${id}-err` : ''}`}
          onChange={(e) => {
            setQuestion(e.target.value)
            if (e.target.value.trim() !== '') setInvalid(false)
          }}
        />
        <p id={`${id}-count`} className="muted small">
          {t('ask.remaining', { n: MAX - question.length })}
        </p>
        {invalid && (
          <p id={`${id}-err`} role="alert" className="field-error">
            {t('ask.empty')}
          </p>
        )}
        <div className="chip-row" role="group" aria-label={t('ask.examples')}>
          {examples.map((ex) => (
            <button key={ex} type="button" className="chip" onClick={() => setQuestion(ex)}>
              {ex}
            </button>
          ))}
        </div>
        <button type="submit" className="button-primary" disabled={busy}>
          {busy ? t('ask.asking') : t('ask.submit')}
        </button>
      </form>
      <div aria-live="polite" className="answer-region">
        {error !== null && <ErrorView error={error} />}
        {answer &&
          (answer.grounded ? (
            <div className="card answer">
              <p className="badge-list">
                <span className="badge badge-info">
                  <span aria-hidden="true">{answer.source === 'llm' ? '✦' : '▤'}</span>
                  <span>{answer.source === 'llm' ? t('ask.sourceLlm') : t('ask.sourceRules')}</span>
                </span>
                <span className="muted">{t('ask.grounded')}</span>
              </p>
              <p>{answer.text}</p>
              {answer.evidence.length > 0 && (
                <>
                  <h3>{t('ask.evidence')}</h3>
                  <ul>
                    {answer.evidence.map((ev, i) => (
                      <li key={i}>
                        <code>{ev}</code>
                      </li>
                    ))}
                  </ul>
                </>
              )}
            </div>
          ) : (
            <div className="card answer answer-neutral">
              <h3>{t('ask.ungrounded')}</h3>
              <p>{answer.text}</p>
              <p className="badge-list">
                <span className="badge badge-info">
                  <span aria-hidden="true">{answer.source === 'llm' ? '✦' : '▤'}</span>
                  <span>{answer.source === 'llm' ? t('ask.sourceLlm') : t('ask.sourceRules')}</span>
                </span>
              </p>
            </div>
          ))}
      </div>
    </>
  )
}
