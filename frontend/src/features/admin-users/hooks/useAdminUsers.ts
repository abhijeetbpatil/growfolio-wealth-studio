import {
  keepPreviousData,
  queryOptions,
  useMutation,
  useQuery,
  useQueryClient,
} from '@tanstack/react-query'
import { toast } from 'sonner'

import { ApiError } from '@/lib/api/client'

import * as svc from '../services/admin-users.api'
import type { RoleInput } from '../types'

export const PAGE_SIZE = 25

export function useAdminUsers(q: string, page: number) {
  return useQuery({
    queryKey: ['admin', 'users', { q, page }],
    queryFn: () => svc.listUsers({ q: q || undefined, limit: PAGE_SIZE, offset: page * PAGE_SIZE }),
    placeholderData: keepPreviousData,
  })
}

export const rolesQuery = queryOptions({ queryKey: ['admin', 'roles'], queryFn: svc.listRoles })

export const permissionsQuery = queryOptions({
  queryKey: ['admin', 'roles', 'permissions'],
  queryFn: svc.listPermissions,
  staleTime: Infinity,
})

const onError = (err: unknown) =>
  toast.error(err instanceof ApiError ? err.message : 'Could not save the change. Try again.')

export function useSetRole() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ id, role }: { id: string; role: string; label: string }) =>
      svc.setRole(id, role),
    onSuccess: (u, { label }) => {
      toast.success(`${u.first_name} ${u.last_name} is now ${label}`)
      return qc.invalidateQueries({ queryKey: ['admin'] })
    },
    onError,
  })
}

export function useSetActive() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ id, active }: { id: string; active: boolean }) => svc.setActive(id, active),
    onSuccess: (u) => {
      toast.success(`${u.first_name} ${u.last_name} ${u.is_active ? 'reactivated' : 'deactivated'}`)
      return qc.invalidateQueries({ queryKey: ['admin', 'users'] })
    },
    onError,
  })
}

/** Creates a role when `key` is undefined, otherwise replaces that role's name and permissions. */
export function useSaveRole() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ key, body }: { key?: string; body: RoleInput }) =>
      key ? svc.updateRole(key, body) : svc.createRole(body),
    onSuccess: (r, { key }) => {
      toast.success(key ? `${r.name} saved` : `${r.name} created`)
      return qc.invalidateQueries({ queryKey: ['admin', 'roles'] })
    },
    onError,
  })
}

export function useDeleteRole() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ key }: { key: string; name: string }) => svc.deleteRole(key),
    onSuccess: (_, { name }) => {
      toast.success(`${name} deleted`)
      return qc.invalidateQueries({ queryKey: ['admin', 'roles'] })
    },
    onError,
  })
}
