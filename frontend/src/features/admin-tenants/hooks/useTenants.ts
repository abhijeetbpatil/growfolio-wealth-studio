import { queryOptions, useMutation, useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'

import { ApiError } from '@/lib/api/client'

import * as svc from '../services/tenants.api'
import type { TenantInput } from '../types'

export const tenantsQuery = (q: string, page: number) =>
  queryOptions({
    queryKey: ['admin', 'tenants', { q, page }],
    queryFn: () => svc.listTenants(q, page),
  })

/** Every tenant, for the super admin's tenant switcher. */
export const tenantChoicesQuery = queryOptions({
  queryKey: ['admin', 'tenants', 'choices'],
  queryFn: () => svc.listTenants('', 0, 100),
  staleTime: 5 * 60_000,
})

const refresh = (qc: ReturnType<typeof useQueryClient>) =>
  qc.invalidateQueries({ queryKey: ['admin', 'tenants'] })

/** Errors are left to the form. */
export function useSaveTenant() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (v: Parameters<typeof svc.updateTenant>[0] | { id: null; body: TenantInput }) =>
      v.id === null ? svc.createTenant(v.body) : svc.updateTenant(v),
    onSuccess: (t) => {
      toast.success(`Saved ${t.name}`)
      return refresh(qc)
    },
  })
}

export function useSetTenantActive() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: svc.setTenantActive,
    onSuccess: (t) => {
      toast.success(`${t.name} ${t.is_active ? 'reactivated' : 'deactivated'}`)
      return refresh(qc)
    },
    onError: (err: unknown) =>
      toast.error(err instanceof ApiError ? err.message : 'Could not save the change. Try again.'),
  })
}
