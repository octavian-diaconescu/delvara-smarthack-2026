import { createHttpClient, type ApiClient } from './client'
import { mockClient } from './mockClient'

export { ApiError } from './client'
export type { ApiClient } from './client'

/** The client every page uses. VITE_USE_MOCKS=1 swaps in the in-memory demo client. */
export const api: ApiClient = import.meta.env.VITE_USE_MOCKS === '1' ? mockClient : createHttpClient()
