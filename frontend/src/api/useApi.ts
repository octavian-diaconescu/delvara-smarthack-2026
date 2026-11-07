import { useCallback, useState } from 'react'
import { useEffect } from 'react'

interface Settled<T> {
  load: () => Promise<T>
  attempt: number
  data: T | null
  error: unknown
}

export interface ApiState<T> {
  data: T | null
  error: unknown
  loading: boolean
  reload: () => void
}

/**
 * Loads data with loading / error state. `load` must be stable (wrap in useCallback);
 * a new `load` or `reload()` starts a new request and shows the loading state again.
 * With `keepPrevious`, the last successful data stays on screen while the new request runs
 * (e.g. a language switch re-fetches explanations without blanking the page).
 */
export function useApi<T>(
  load: () => Promise<T>,
  { keepPrevious = false }: { keepPrevious?: boolean } = {},
): ApiState<T> {
  const [attempt, setAttempt] = useState(0)
  const [settled, setSettled] = useState<Settled<T> | null>(null)

  useEffect(() => {
    let cancelled = false
    load().then(
      (data) => {
        if (!cancelled) setSettled({ load, attempt, data, error: null })
      },
      (error: unknown) => {
        if (!cancelled) setSettled({ load, attempt, data: null, error })
      },
    )
    return () => {
      cancelled = true
    }
  }, [load, attempt])

  const reload = useCallback(() => setAttempt((n) => n + 1), [])
  const current = settled !== null && settled.load === load && settled.attempt === attempt
  const previous = keepPrevious && settled !== null ? settled.data : null
  return {
    data: current ? settled.data : previous,
    error: current ? settled.error : null,
    loading: !current,
    reload,
  }
}
