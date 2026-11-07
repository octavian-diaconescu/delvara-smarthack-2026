/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** '1' replaces the HTTP client with the in-memory mock client. */
  readonly VITE_USE_MOCKS?: string
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}
