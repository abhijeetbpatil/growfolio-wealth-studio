import { queryOptions, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect } from 'react'

import { ApiError } from '@/lib/api/client'

import * as svc from '../services/access.api'
import type { AIEventName, FeatureAccess } from '../types'

export const aiAccessQuery = queryOptions({
  queryKey: ['ai', 'access'],
  queryFn: svc.fetchAccess,
  staleTime: 30_000,
})

/** Whether this person can use an AI feature now, why not, and what it costs them. Undefined while
 *  loading, or when the feature isn't theirs to see. */
export function useAiFeature(key: string) {
  const { data } = useQuery(aiAccessQuery)
  return { feature: data?.features.find((f) => f.key === key), balance: data?.balance_inr }
}

// Same as the copilot page: when AI isn't on for this person, the ask bar isn't there.
const HIDDEN = new Set(['ai_off', 'feature_off', 'no_permission'])
/** Whether the ask bar is there for this person; anything that opens it checks this first. */
export const isAskShown = (feature: FeatureAccess | undefined): feature is FeatureAccess =>
  feature !== undefined && !HIDDEN.has(feature.reason ?? '')
export const useAskShown = () => isAskShown(useAiFeature('copilot.chat').feature)

/** Refetches access after an AI call: the balance moved, or a refusal means the state changed. */
export function useRefreshAccess() {
  const qc = useQueryClient()
  return () => {
    void qc.invalidateQueries({ queryKey: aiAccessQuery.queryKey })
    void qc.invalidateQueries({ queryKey: ['wallet'] })
  }
}

/** Codes the API uses when an AI feature is refused before it runs (no charge). */
export const isAiRefusal = (err: unknown) => err instanceof ApiError && err.code.startsWith('ai_')

/** Records an outcome. Best effort: a lost event must never break the page. */
export const recordAiEvent = (feature: string, event: AIEventName, refId?: string) =>
  svc.postEvent(feature, event, refId).catch(() => undefined)

/** Counts that this person saw the feature today; the server keeps one per person per day. */
export function useExposed(feature: string, enabled = true) {
  useEffect(() => {
    if (enabled) void recordAiEvent(feature, 'exposed')
  }, [feature, enabled])
}
