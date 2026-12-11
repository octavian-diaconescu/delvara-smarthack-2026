import { api } from '../api'
import { useLang, useT } from '../i18n'

/** FR-14: opens the server-rendered report in a new tab, in the current UI language. */
export function ReportButton({ scanId }: { scanId: number }) {
  const t = useT()
  const { lang } = useLang()
  if (!api.supportsReport) {
    return (
      <p className="report-box">
        <span className="button button-disabled" aria-disabled="true">
          {t('report.button')}
        </span>
        <span className="muted">{t('report.unavailable')}</span>
      </p>
    )
  }
  return (
    <p className="report-box">
      <a className="button button-primary" href={api.reportUrl(scanId, lang)} target="_blank" rel="noopener noreferrer">
        {t('report.button')}
      </a>
    </p>
  )
}
