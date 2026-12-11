import { Link } from 'react-router-dom'
import type { ScanRecord } from '../api/types'
import { pickByLang, useLang, useT } from '../i18n'

/** Shown on /scans/:id instead of findings, devices, Q&A and report when the file could not be analysed. */
export function ScanErrorView({ record }: { record: ScanRecord }) {
  const t = useT()
  const { lang } = useLang()
  const sentence = pickByLang(lang, 'error', record) || t('scanError.generic')
  return (
    <section className="error-panel" aria-labelledby="scan-error-title">
      <h2 id="scan-error-title">
        <span aria-hidden="true">✕</span>
        <span>{t('scanError.title')}</span>
      </h2>
      <p>
        <strong>{t('scanError.file')}:</strong> <span>{record.file}</span>
      </p>
      <p>{sentence}</p>
      <p>{t('scanError.reassure')}</p>
      <h3>{t('scanError.helpTitle')}</h3>
      <ul>
        <li>{t('scanError.help1')}</li>
        <li>{t('scanError.help2')}</li>
        <li>{t('scanError.help3')}</li>
      </ul>
      <details>
        <summary>{t('scanError.techSummary')}</summary>
        {record.result.error ? <pre>{record.result.error}</pre> : <p>{t('scanError.techNone')}</p>}
      </details>
      <div className="action-row">
        <Link className="button button-primary" to="/scans">
          {t('scanError.upload')}
        </Link>
        <Link to="/">{t('scanError.dashboard')}</Link>
      </div>
    </section>
  )
}
