import '@testing-library/jest-dom/vitest'
import { cleanup } from '@testing-library/react'
import { afterEach } from 'vitest'

// jsdom has no HTMLDialogElement.showModal/close: emulate them, including Esc -> `cancel`.
if (typeof HTMLDialogElement !== 'undefined' && typeof HTMLDialogElement.prototype.showModal !== 'function') {
  HTMLDialogElement.prototype.showModal = function showModal(this: HTMLDialogElement) {
    this.setAttribute('open', '')
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== 'Escape' || !this.isConnected) return
      const cancel = new Event('cancel', { cancelable: true })
      this.dispatchEvent(cancel)
      if (!cancel.defaultPrevented) this.close()
    }
    document.addEventListener('keydown', onKey)
    this.addEventListener('close', () => document.removeEventListener('keydown', onKey), { once: true })
  }
  HTMLDialogElement.prototype.close = function close(this: HTMLDialogElement) {
    if (!this.hasAttribute('open')) return
    this.removeAttribute('open')
    this.dispatchEvent(new Event('close'))
  }
}

afterEach(() => {
  cleanup()
  try {
    localStorage.clear()
  } catch {
    /* storage unavailable */
  }
})
