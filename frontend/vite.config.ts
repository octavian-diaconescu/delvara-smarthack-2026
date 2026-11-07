import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// The proxy target is read from the environment so it works both on the host
// (default) and in a container (set by docker-compose).
const target = process.env.VITE_API_PROXY_TARGET ?? 'http://localhost:8000'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/api': { target, changeOrigin: true },
    },
  },
})
