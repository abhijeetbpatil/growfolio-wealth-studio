import { api, unwrap } from '@/lib/api/client'

import type { Role, UserPage } from '../types'

export const listUsers = (params: {
  q?: string
  limit: number
  offset: number
}): Promise<UserPage> => unwrap(api.GET('/api/v1/admin/users', { params: { query: params } }))

export const setRole = (userId: string, role: Role) =>
  unwrap(
    api.PUT('/api/v1/admin/users/{user_id}/role', {
      params: { path: { user_id: userId } },
      body: { role },
    }),
  )

export const setActive = (userId: string, is_active: boolean) =>
  unwrap(
    api.PUT('/api/v1/admin/users/{user_id}/active', {
      params: { path: { user_id: userId } },
      body: { is_active },
    }),
  )
