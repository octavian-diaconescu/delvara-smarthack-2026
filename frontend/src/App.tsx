import { useEffect, useState } from 'react'

type Health = { status?: unknown; version?: unknown }

function App() {
  const [apiState, setApiState] = useState('Checking API…')

  useEffect(() => {
    const controller = new AbortController()
    fetch('/api/health', { signal: controller.signal })
      .then(async (res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`)
        const body = (await res.json()) as Health
        setApiState(`API: ${String(body.status)} (version ${String(body.version)})`)
      })
      .catch((err: unknown) => {
        if (err instanceof DOMException && err.name === 'AbortError') return
        setApiState('API unreachable')
      })
    return () => controller.abort()
  }, [])

  return (
    <main>
      <h1>Delvara</h1>
      <p role="status">{apiState}</p>
    </main>
  )
}

export default App
