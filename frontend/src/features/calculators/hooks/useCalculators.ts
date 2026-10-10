import {
  queryOptions,
  useMutation,
  useQuery,
  useQueryClient,
  useSuspenseQuery,
} from '@tanstack/react-query'
import { toast } from 'sonner'

import { useDebounced } from '@/hooks/useDebounced'
import { ApiError } from '@/lib/api/client'

import {
  calculate,
  createPlan,
  deletePlan,
  fetchCatalogue,
  fetchPlan,
  listPlans,
  updatePlan,
} from '../services/calculators.api'
import type { FieldErrors, Inputs, PlanCreate, PlanUpdate } from '../types'

// The catalogue only changes on deploy.
export const catalogueQuery = queryOptions({
  queryKey: ['calculators'] as const,
  queryFn: fetchCatalogue,
  staleTime: Infinity,
})

export const plansQuery = queryOptions({ queryKey: ['plans'] as const, queryFn: listPlans })

export const planQuery = (id: string) =>
  queryOptions({ queryKey: ['plans', id] as const, queryFn: () => fetchPlan(id) })

export const useCatalogue = () => useSuspenseQuery(catalogueQuery).data

export function useCalculator(key: string) {
  return useCatalogue().find((c) => c.key === key)
}

/** Recalculates on the server as the user types. Results are pure functions of the inputs,
 *  so they never go stale, and the previous result stays on screen while the next loads. */
export function useCalculation(key: string, inputs: Inputs) {
  const debounced = useDebounced(inputs, 300)
  return useQuery({
    queryKey: ['calc', key, debounced] as const,
    queryFn: ({ signal }) => calculate(key, debounced, signal),
    staleTime: Infinity,
    retry: false,
    placeholderData: (prev, prevQuery) => (prevQuery?.queryKey[1] === key ? prev : undefined),
  })
}

/** 422 details keyed by their path below the body: ["body","debts",0,"balance"] -> "debts.0.balance". */
export function fieldErrors(err: unknown): FieldErrors {
  if (!(err instanceof ApiError) || err.code !== 'validation_error' || !Array.isArray(err.details))
    return {}
  const out: FieldErrors = {}
  for (const d of err.details as { loc: (string | number)[]; msg: string }[]) {
    const path = d.loc.slice(1).join('.')
    out[path] ??= d.msg.replace(/^Value error, /, '')
  }
  return out
}

const onError = (err: unknown) =>
  toast.error(err instanceof ApiError ? err.message : 'Could not save the plan. Try again.')

export function useCreatePlan() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (body: PlanCreate) => createPlan(body),
    onSuccess: (plan) => {
      qc.setQueryData(planQuery(plan.id).queryKey, plan)
      toast.success(`Saved “${plan.name}”`)
      return qc.invalidateQueries({ queryKey: plansQuery.queryKey, exact: true })
    },
    onError,
  })
}

export function useUpdatePlan() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ id, body }: { id: string; body: PlanUpdate }) => updatePlan(id, body),
    onSuccess: (plan) => {
      qc.setQueryData(planQuery(plan.id).queryKey, plan)
      toast.success(`Saved changes to “${plan.name}”`)
      return qc.invalidateQueries({ queryKey: plansQuery.queryKey, exact: true })
    },
    onError,
  })
}

export function useDeletePlan() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ id }: { id: string; name: string }) => deletePlan(id),
    onSuccess: (_, { id, name }) => {
      qc.removeQueries({ queryKey: planQuery(id).queryKey })
      toast.success(`Deleted “${name}”`)
      return qc.invalidateQueries({ queryKey: plansQuery.queryKey, exact: true })
    },
    onError: (err: unknown) =>
      toast.error(err instanceof ApiError ? err.message : 'Could not delete the plan. Try again.'),
  })
}
