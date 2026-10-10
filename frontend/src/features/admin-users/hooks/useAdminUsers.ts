import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'

import { ApiError } from '@/lib/api/client'

import { listUsers, setActive, setRole } from '../services/admin-users.api'
import type { Role } from '../types'

export const PAGE_SIZE = 25

export function useAdminUsers(q: string, page: number) {
  return useQuery({
    queryKey: ['admin', 'users', { q, page }],
    queryFn: () => listUsers({ q: q || undefined, limit: PAGE_SIZE, offset: page * PAGE_SIZE }),
    placeholderData: keepPreviousData,
  })
}

const onError = (err: unknown) =>
  toast.error(err instanceof ApiError ? err.message : 'Could not save the change. Try again.')

export function useSetRole() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ id, role }: { id: string; role: Role }) => setRole(id, role),
    onSuccess: (u) => {
      toast.success(`${u.first_name} ${u.last_name} is now ${u.role.replace('_', ' ')}`)
      return qc.invalidateQueries({ queryKey: ['admin', 'users'] })
    },
    onError,
  })
}

export function useSetActive() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ id, active }: { id: string; active: boolean }) => setActive(id, active),
    onSuccess: (u) => {
      toast.success(`${u.first_name} ${u.last_name} ${u.is_active ? 'reactivated' : 'deactivated'}`)
      return qc.invalidateQueries({ queryKey: ['admin', 'users'] })
    },
    onError,
  })
}
