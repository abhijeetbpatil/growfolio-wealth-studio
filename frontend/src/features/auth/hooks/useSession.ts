import { queryOptions, useQuery, type QueryClient } from '@tanstack/react-query'

import { getAccessToken, refreshAccessToken } from '@/lib/api/client'

import { fetchMe } from '../services/auth.api'
import type { Me, Permission } from '../types'

/** The signed-in user, or null. On first load it tries the refresh cookie, so a reload keeps you signed in. */
export const sessionQuery = queryOptions({
  queryKey: ['session'] as const,
  queryFn: async (): Promise<Me | null> => {
    if (!getAccessToken() && !(await refreshAccessToken())) return null
    try {
      return await fetchMe()
    } catch {
      return null
    }
  },
  staleTime: Infinity,
  retry: false,
})

export const loadSession = (qc: QueryClient) => qc.ensureQueryData(sessionQuery)

export function useSession() {
  const { data } = useQuery(sessionQuery)
  return data ?? null
}

export function useMe(): Me {
  const me = useSession()
  if (!me) throw new Error('useMe() used outside an authenticated route')
  return me
}

export const can = (me: Me | null, perm: Permission) => !!me?.permissions.includes(perm)
export const canAny = (me: Me | null, perms: readonly Permission[]) => perms.some((p) => can(me, p))

/** Everything that opens some part of the admin area. */
export const ADMIN_PERMISSIONS: readonly Permission[] = [
  'users.read',
  'content.manage',
  'catalog.manage',
  'wallet.manage',
  'sales.read',
  'audit.read',
  'ai.usage.read',
  'ai.manage',
  'roles.manage',
  'tenants.manage',
]
