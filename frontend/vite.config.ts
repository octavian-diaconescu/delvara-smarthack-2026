import path from 'node:path'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

// The proxy target is read from the environment so it works both on the host
// (default) and in a container (set by docker-compose).
const target = process.env.VITE_API_PROXY_TARGET ?? 'http://localhost:8000'

// Mock AnalysisResult files, bundled only for VITE_USE_MOCKS=1 and the test runner; any
// other build points the alias at a folder that does not exist, so the glob is empty and no
// demo data ships with the real app. When the folder is absent (e.g. the web container
// mounts only frontend/) the glob simply finds nothing.
const useMocks = process.env.VITE_USE_MOCKS === '1' || process.env.VITEST === 'true'
const mocksDir = useMocks
  ? (process.env.VITE_MOCKS_DIR ?? path.resolve(import.meta.dirname, '../tests/fixtures/mocks'))
  : path.resolve(import.meta.dirname, 'src/api/__no_mocks__')

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: { '@mocks': mocksDir },
  },
  server: {
    // Allow the dev server to serve the mock fixtures that live outside frontend/.
    fs: { allow: [path.resolve(import.meta.dirname, '..'), mocksDir] },
    proxy: {
      '/api': { target, changeOrigin: true },
    },
  },
  test: {
    environment: 'jsdom',
    setupFiles: ['./src/test/setup.ts'],
    include: ['src/**/*.test.{ts,tsx}'],
    // Tests never touch the backend: the API client is the in-memory mock.
    env: { VITE_USE_MOCKS: '1' },
  },
})
