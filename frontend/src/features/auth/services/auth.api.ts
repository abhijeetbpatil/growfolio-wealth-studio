import { api, ApiError, setAccessToken, unwrap } from '@/lib/api/client'

import type { Me, RegisterInput } from '../types'

export async function login(email: string, password: string): Promise<void> {
  const res = await fetch('/api/v1/auth/token', {
    method: 'POST',
    credentials: 'same-origin',
    headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
    body: new URLSearchParams({ grant_type: 'password', username: email, password }),
  })
  const body: unknown = await res.json().catch(() => null)
  if (!res.ok) throw new ApiError(res.status, body)
  const { access_token, expires_in } = body as { access_token: string; expires_in: number }
  setAccessToken(access_token, expires_in)
}

export async function logout(): Promise<void> {
  try {
    await api.POST('/api/v1/auth/logout')
  } finally {
    setAccessToken(null)
  }
}

export const fetchMe = (): Promise<Me> => unwrap(api.GET('/api/v1/auth/me'))

export const register = (body: RegisterInput) => unwrap(api.POST('/api/v1/auth/register', { body }))

export const forgotPassword = (email: string) =>
  unwrap(api.POST('/api/v1/auth/password/forgot', { body: { email } }))

export const resetPassword = (token: string, new_password: string) =>
  unwrap(api.POST('/api/v1/auth/password/reset', { body: { token, new_password } }))

export const changePassword = (current_password: string, new_password: string) =>
  unwrap(api.POST('/api/v1/auth/password/change', { body: { current_password, new_password } }))
