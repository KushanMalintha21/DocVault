import type { AuthClient } from '@/lib/auth'

/** Base URL of the API, without the version prefix. */
const API_BASE = (import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000').replace(/\/+$/, '')

export class ApiError extends Error {
  readonly status: number

  constructor(status: number, message: string) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

type TokenSource = Pick<AuthClient, 'getAccessToken' | 'refresh'>

async function send(auth: TokenSource, path: string, init?: RequestInit): Promise<Response> {
  const token = await auth.getAccessToken()
  if (!token) throw new ApiError(401, 'Not signed in')
  const headers = new Headers(init?.headers)
  headers.set('Authorization', `Bearer ${token}`)
  return fetch(`${API_BASE}/api/v1${path}`, { ...init, headers })
}

/**
 * Calls the API with the signed-in user's access token. A 401 is retried once after refreshing the
 * token. Temporary hand-written wrapper: it is replaced by the client generated from the OpenAPI
 * schema (API_DESIGN.md) once that exists.
 */
export async function apiRequest<T>(
  auth: TokenSource,
  path: string,
  init?: RequestInit,
): Promise<T> {
  let response = await send(auth, path, init)
  if (response.status === 401 && (await auth.refresh())) {
    response = await send(auth, path, init)
  }
  if (!response.ok) throw new ApiError(response.status, `Request failed with ${response.status}`)
  return (await response.json()) as T
}
