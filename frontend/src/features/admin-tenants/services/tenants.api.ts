import { api, unwrap } from '@/lib/api/client'

import type { TenantInput, TenantPatch } from '../types'

export const PAGE_SIZE = 25

export const listTenants = (q: string, page: number, limit = PAGE_SIZE) =>
  unwrap(
    api.GET('/api/v1/admin/tenants', {
      params: { query: { q: q || undefined, limit, offset: page * limit } },
    }),
  )

export const createTenant = (body: TenantInput) =>
  unwrap(api.POST('/api/v1/admin/tenants', { body }))

export const updateTenant = ({ id, body }: { id: string; body: TenantPatch }) =>
  unwrap(
    api.PATCH('/api/v1/admin/tenants/{tenant_id}', { params: { path: { tenant_id: id } }, body }),
  )

export const setTenantActive = ({ id, active }: { id: string; active: boolean; name: string }) =>
  unwrap(
    api.PUT('/api/v1/admin/tenants/{tenant_id}/active', {
      params: { path: { tenant_id: id } },
      body: { is_active: active },
    }),
  )
