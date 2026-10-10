import createClient, { type Middleware } from 'openapi-fetch'

import type { paths } from './schema'

/** Mirrors the backend envelope: {"error": {code, message, details, request_id}}. */
export class ApiError extends Error {
  readonly status: number
  readonly code: string
  readonly details: unknown
  readonly requestId: string | null

  constructor(status: number, body: unknown) {
    const err = (body as { error?: Record<string, unknown> } | null)?.error ?? {}
    super(typeof err.message === 'string' ? err.message : `Request failed (${status})`)
    this.status = status
    this.code = typeof err.code === 'string' ? err.code : 'unknown_error'
    this.details = err.details ?? null
    this.requestId = typeof err.request_id === 'string' ? err.request_id : null
  }

  /** Field-level messages from a 422, keyed by the last path segment (e.g. "email"). */
  fieldErrors(): Record<string, string> {
    if (this.code !== 'validation_error' || !Array.isArray(this.details)) return {}
    const out: Record<string, string> = {}
    for (const d of this.details as { loc: (string | number)[]; msg: string }[]) {
      const field = d.loc.at(-1)
      if (typeof field === 'string' && !(field in out))
        out[field] = d.msg.replace(/^Value error, /, '')
    }
    return out
  }
}

// Access token lives in memory only; the refresh token is an httpOnly cookie the JS never sees.
let accessToken: string | null = null
let expiresAt = 0
const SKEW_MS = 30_000

export const getAccessToken = () => accessToken
export function setAccessToken(token: string | null, expiresInSeconds = 0) {
  accessToken = token
  expiresAt = token ? Date.now() + expiresInSeconds * 1000 : 0
}

let refreshing: Promise<boolean> | null = null

/** Exchanges the refresh cookie for a new access token. Concurrent callers share one request,
 *  which matters because the server rotates the cookie and treats reuse as theft. */
export function refreshAccessToken(): Promise<boolean> {
  refreshing ??= fetch('/api/v1/auth/token', {
    method: 'POST',
    credentials: 'same-origin',
    headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
    body: new URLSearchParams({ grant_type: 'refresh_token' }),
  })
    .then(async (r) => {
      if (!r.ok) {
        setAccessToken(null)
        return false
      }
      const body = (await r.json()) as { access_token: string; expires_in: number }
      setAccessToken(body.access_token, body.expires_in)
      return true
    })
    .catch(() => false)
    .finally(() => {
      refreshing = null
    })
  return refreshing
}

const authMiddleware: Middleware = {
  // Refresh shortly before expiry instead of retrying after a 401, so request bodies are never replayed.
  async onRequest({ request }) {
    if (request.headers.has('Authorization')) return request
    if (accessToken && Date.now() > expiresAt - SKEW_MS) await refreshAccessToken()
    if (accessToken) request.headers.set('Authorization', `Bearer ${accessToken}`)
    return request
  },
}

export const api = createClient<paths>({
  baseUrl: window.location.origin,
  credentials: 'same-origin',
})
api.use(authMiddleware)

/** Unwraps an openapi-fetch result: returns data or throws ApiError. */
export async function unwrap<T>(
  promise: Promise<{ data?: T; error?: unknown; response: Response }>,
): Promise<T> {
  const { data, error, response } = await promise
  if (!response.ok) throw new ApiError(response.status, error)
  return data as T
}
