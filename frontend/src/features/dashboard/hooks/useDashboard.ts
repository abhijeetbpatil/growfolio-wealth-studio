import { queryOptions, useMutation, useQueryClient, useSuspenseQuery } from '@tanstack/react-query'
import { toast } from 'sonner'

import { ApiError } from '@/lib/api/client'

import * as svc from '../services/dashboard.api'

// Both read across every tracker, so refetch on each visit rather than invalidating from everywhere.
export const dashboardQuery = queryOptions({
  queryKey: ['dashboard'],
  queryFn: svc.fetchDashboard,
  staleTime: 0,
})
export const insightsQuery = queryOptions({
  queryKey: ['ai', 'insights'],
  queryFn: svc.fetchInsights,
  staleTime: 0,
  // An AI version is being written in the background; check back until it lands.
  refetchInterval: (q) => (q.state.data?.refreshing ? 4000 : false),
})

export const useDashboard = () => useSuspenseQuery(dashboardQuery).data
export const useInsights = () => useSuspenseQuery(insightsQuery).data

export function useRefreshInsights() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: svc.refreshInsights,
    onSuccess: (data) => qc.setQueryData(insightsQuery.queryKey, data),
    onError: (err: unknown) =>
      toast.error(err instanceof ApiError ? err.message : 'Could not refresh. Try again.'),
  })
}
