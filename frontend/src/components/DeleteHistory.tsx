import { useEffect, useRef, useState } from 'react'
import { api, ApiError } from '../api'
import type { Deleted } from '../api/types'
import { pickByLang, useLang, useT } from '../i18n'

/** NFR-02: one-click erase, behind a native modal confirmation (Cancel has initial focus). */
export function DeleteHistory({ onDeleted }: { onDeleted: (result: Deleted) => void }) {
  const t = useT()
  const { lang } = useLang()
  const [open, setOpen] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<unknown>(null)
  const trigger = useRef<HTMLButtonElement>(null)
  const dialogRef = useRef<HTMLDialogElement>(null)
  const cancelRef = useRef<HTMLButtonElement>(null)

  useEffect(() => {
    if (!open) return
    const dialog = dialogRef.current
    if (dialog && !dialog.open) dialog.showModal()
    // React's autoFocus runs while the dialog is still closed; focus explicitly once it is open.
    cancelRef.current?.focus()
  }, [open])

  // Return focus to the trigger only after the modal is gone: while it is open the rest of the
  // page is inert, so focusing the trigger from the close handler would land on <body>.
  const wasOpen = useRef(false)
  useEffect(() => {
    if (wasOpen.current && !open) trigger.current?.focus()
    wasOpen.current = open
  }, [open])

  const close = () => {
    setOpen(false)
    setError(null)
  }

  const confirm = async () => {
    setBusy(true)
    setError(null)
    try {
      const result = await api.deleteHistory()
      setBusy(false)
      setOpen(false)
      onDeleted(result)
    } catch (e) {
      setBusy(false)
      setError(e)
    }
  }

  const errorText =
    error === null ? null : error instanceof ApiError ? pickByLang(lang, 'message', error) : t('common.errorUnknown')

  return (
    <>
      <button
        ref={trigger}
        type="button"
        className="button-danger"
        onClick={() => {
          setError(null)
          setOpen(true)
        }}
      >
        {t('history.deleteButton')}
      </button>
      {open && (
        <dialog
          ref={dialogRef}
          className="modal"
          aria-labelledby="delete-title"
          aria-describedby="delete-body"
          onCancel={(e) => {
            e.preventDefault()
            if (!busy) close()
          }}
        >
          <h2 id="delete-title">{t('history.deleteDialogTitle')}</h2>
          <p id="delete-body">{t('history.deleteBody')}</p>
          {errorText !== null && (
            <p role="alert" className="error-box">
              {errorText}
            </p>
          )}
          <div className="modal-actions">
            <button ref={cancelRef} type="button" onClick={close} disabled={busy}>
              {t('history.deleteCancel')}
            </button>
            <button type="button" className="button-danger" onClick={confirm} disabled={busy}>
              {busy ? t('history.deleting') : t('history.deleteConfirm')}
            </button>
          </div>
        </dialog>
      )}
    </>
  )
}
