import { useCallback, useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../api'
import { useApi } from '../api/useApi'
import { Page } from '../components/Page'
import { InboxImport } from '../components/InboxImport'
import { ScanTable } from '../components/ScanTable'
import { EmptyState, ErrorView, Loaded } from '../components/StateViews'
import { useT } from '../i18n'

function UploadForm() {
  const t = useT()
  const navigate = useNavigate()
  const [file, setFile] = useState<File | null>(null)
  const [label, setLabel] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<unknown>(null)
  const [missingFile, setMissingFile] = useState(false)
  const [status, setStatus] = useState('')

  async function onSubmit(e: FormEvent) {
    e.preventDefault()
    if (!file) {
      setMissingFile(true)
      return
    }
    setMissingFile(false)
    setBusy(true)
    setError(null)
    setStatus(t('scans.statusUploading', { file: file.name }))
    try {
      const record = await api.uploadScan(file, label.trim() || undefined)
      navigate(`/scans/${record.id}`)
    } catch (err) {
      setError(err)
      setStatus(t('scans.statusFailed'))
      setBusy(false)
    }
  }

  return (
    <section className="card" aria-labelledby="upload-title">
      <h2 id="upload-title">{t('scans.uploadTitle')}</h2>
      <form onSubmit={onSubmit}>
        <div className="field">
          <label htmlFor="scan-file">{t('scans.fileLabel')}</label>
          <input
            id="scan-file"
            type="file"
            accept=".xml,text/xml,application/xml"
            aria-describedby={missingFile ? 'scan-file-error' : undefined}
            aria-invalid={missingFile}
            onChange={(e) => setFile(e.target.files?.[0] ?? null)}
          />
          {missingFile && (
            <span id="scan-file-error" role="alert">
              {t('scans.noFile')}
            </span>
          )}
        </div>
        <div className="field">
          <label htmlFor="scan-label">{t('scans.labelLabel')}</label>
          <input id="scan-label" type="text" maxLength={100} value={label} onChange={(e) => setLabel(e.target.value)} />
        </div>
        <button type="submit" className="button-primary" disabled={busy}>
          {busy ? t('scans.uploading') : t('scans.submit')}
        </button>
      </form>
      <p aria-live="polite" className="status-line muted">
        {status}
      </p>
      {error !== null && <ErrorView error={error} />}
    </section>
  )
}

export function ScansPage() {
  const t = useT()
  const state = useApi(useCallback(() => api.listScans(), []))
  return (
    <Page title={t('title.scans')}>
      <UploadForm />
      <InboxImport />
      <h2>{t('scans.listTitle')}</h2>
      <Loaded state={state}>
        {(scans) => (scans.length === 0 ? <EmptyState body={t('scans.empty')} /> : <ScanTable scans={scans} />)}
      </Loaded>
    </Page>
  )
}
