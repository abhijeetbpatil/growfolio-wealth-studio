import { queryOptions, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'

import { ApiError } from '@/lib/api/client'

import * as svc from '../services/inbox.api'
import type { NudgeArea } from '../types'

// Reading the inbox re-checks the nudges against the person's figures, and every successful
// mutation refetches it (see query-client.ts), so a fixed goal's nudge clears straight away.
export const inboxQuery = queryOptions({ queryKey: ['inbox'], queryFn: svc.fetchInbox })

export const useInbox = () => useQuery(inboxQuery)

/** This page's nudges, most urgent first. Empty while loading: nudges never hold a page up. */
export function useNudges(area: NudgeArea) {
  const { data } = useQuery({
    ...inboxQuery,
    select: (inbox) => inbox.items.filter((n) => n.area === area),
  })
  return data ?? []
}

const onError = (err: unknown) =>
  toast.error(err instanceof ApiError ? err.message : 'Could not update your inbox. Try again.')

export const useMarkRead = () => useMutation({ mutationFn: svc.markRead, onError })
export const useMarkAllRead = () => useMutation({ mutationFn: svc.markAllRead, onError })
export const useDismiss = () => useMutation({ mutationFn: svc.dismiss, onError })
export function useWeeklyDigest() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: svc.setWeeklyDigest,
    onSuccess: ({ weekly_digest: on }) => {
      // Keep the switch where it was put while the inbox refetches.
      qc.setQueryData(inboxQuery.queryKey, (old) => old && { ...old, weekly_digest: on })
      toast.success(on ? 'Weekly digest turned on.' : 'Weekly digest turned off.')
    },
    onError,
  })
}
