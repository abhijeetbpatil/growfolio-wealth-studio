import {
  keepPreviousData,
  queryOptions,
  useMutation,
  useQuery,
  useQueryClient,
  useSuspenseQuery,
} from '@tanstack/react-query'
import { useMemo } from 'react'
import { toast } from 'sonner'

import { useDebounced } from '@/hooks/useDebounced'
import { ApiError } from '@/lib/api/client'

import * as svc from '../services/tax.api'
import type { TaxPlan, TaxPlanIn } from '../types'

// The rules only change on deploy.
export const yearsQuery = queryOptions({
  queryKey: ['tax', 'years'],
  queryFn: svc.fetchYears,
  staleTime: Infinity,
})
export const taxPlanQuery = (fy: string) =>
  queryOptions({ queryKey: ['tax', 'plans', fy] as const, queryFn: () => svc.fetchPlan(fy) })

export const useYears = () => useSuspenseQuery(yearsQuery).data
export const useTaxPlan = (fy: string) => useSuspenseQuery(taxPlanQuery(fy)).data

/**
 * Recomputes the report as the inputs change, without saving. `body` is null while the form is
 * invalid; the last good report stays on screen. The plan's own report seeds its unchanged inputs.
 */
export function useLiveReport(plan: TaxPlan, body: TaxPlanIn | null) {
  // Debounce the JSON, not the object: a fresh but equal object each render would never settle.
  const json = useDebounced(body && JSON.stringify(body), 300)
  const debounced = useMemo(() => (json ? (JSON.parse(json) as TaxPlanIn) : null), [json])
  const unchanged =
    debounced !== null &&
    debounced.regime === plan.regime &&
    Object.entries(plan.inputs).every(
      ([k, v]) => String(debounced.inputs[k as keyof TaxPlanIn['inputs']]) === String(v),
    )
  return useQuery({
    queryKey: ['tax', 'compute', plan.financial_year, debounced] as const,
    queryFn: ({ signal }) =>
      svc.computeTax({ financial_year: plan.financial_year, ...(debounced as TaxPlanIn) }, signal),
    enabled: debounced !== null,
    initialData: unchanged ? plan.report : undefined,
    staleTime: Infinity,
    retry: false,
    placeholderData: keepPreviousData,
  })
}

export function useSaveTaxPlan() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: svc.savePlan,
    onSuccess: (plan) => {
      qc.setQueryData(taxPlanQuery(plan.financial_year).queryKey, plan)
      toast.success('Tax plan saved')
    },
  })
}

export function useDeleteTaxPlan() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: svc.deletePlan,
    onSuccess: (_, fy) => {
      toast.success('Saved plan cleared')
      return qc.invalidateQueries({ queryKey: taxPlanQuery(fy).queryKey })
    },
    onError: (err: unknown) =>
      toast.error(err instanceof ApiError ? err.message : 'Could not clear the plan. Try again.'),
  })
}
