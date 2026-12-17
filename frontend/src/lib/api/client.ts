import createClient from 'openapi-fetch'
import type { AuthClient } from '@/lib/auth'
import type { components, paths } from './schema'

/** Base URL of the API, without the `/api/v1` prefix (the generated paths include it). */
const API_BASE = (import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000').replace(/\/+$/, '')

export type Schemas = components['schemas']

export class ApiError extends Error {
  readonly status: number

  constructor(status: number, message: string) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

type TokenSource = Pick<AuthClient, 'getAccessToken' | 'refresh'>

/**
 * A typed client for the whole API, generated from backend/openapi.json (`npm run api:generate`).
 * Every request carries the signed-in user's access token; a 401 is retried once after refreshing
 * it. All calls need a signed-in user, so do not use this for the unauthenticated health endpoints.
 */
export function createApiClient(auth: TokenSource) {
  async function authedFetch(request: Request): Promise<Response> {
    const retry = request.clone()
    const token = await auth.getAccessToken()
    if (!token) throw new ApiError(401, 'Not signed in')
    request.headers.set('Authorization', `Bearer ${token}`)
    const response = await fetch(request)
    if (response.status !== 401 || !(await auth.refresh())) return response

    const fresh = await auth.getAccessToken()
    if (!fresh) return response
    retry.headers.set('Authorization', `Bearer ${fresh}`)
    return fetch(retry)
  }

  return createClient<paths>({ baseUrl: API_BASE, fetch: authedFetch })
}

export type ApiClient = ReturnType<typeof createApiClient>

/**
 * Turns a client result into its data, or throws an `ApiError` carrying the status and the
 * problem+json `detail`. Lets TanStack Query treat API failures as errors.
 */
export function unwrap<T>(result: { data?: T; error?: unknown; response: Response }): T {
  if (result.response.ok) return result.data as T
  const detail =
    typeof result.error === 'object' && result.error !== null && 'detail' in result.error
      ? String((result.error as { detail: unknown }).detail)
      : `Request failed with ${result.response.status}`
  throw new ApiError(result.response.status, detail)
}
