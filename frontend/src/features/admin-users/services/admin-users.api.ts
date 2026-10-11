import { api, unwrap } from '@/lib/api/client'

import type { RoleInput, UserPage } from '../types'

export const listUsers = (params: {
  q?: string
  limit: number
  offset: number
}): Promise<UserPage> => unwrap(api.GET('/api/v1/admin/users', { params: { query: params } }))

export const setRole = (userId: string, role: string) =>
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

export const listRoles = () => unwrap(api.GET('/api/v1/admin/roles'))

export const listPermissions = () => unwrap(api.GET('/api/v1/admin/roles/permissions'))

export const createRole = (body: RoleInput) => unwrap(api.POST('/api/v1/admin/roles', { body }))

export const updateRole = (key: string, body: RoleInput) =>
  unwrap(api.PUT('/api/v1/admin/roles/{key}', { params: { path: { key } }, body }))

export const deleteRole = (key: string) =>
  unwrap(api.DELETE('/api/v1/admin/roles/{key}', { params: { path: { key } } }))
