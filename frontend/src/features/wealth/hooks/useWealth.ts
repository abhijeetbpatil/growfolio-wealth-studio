import {
  queryOptions,
  useMutation,
  useQueryClient,
  useSuspenseQuery,
  type QueryKey,
} from '@tanstack/react-query'
import { toast } from 'sonner'

import { ApiError } from '@/lib/api/client'

import * as svc from '../services/wealth.api'

export const HISTORY_DAYS = 365

export const netWorthQuery = queryOptions({ queryKey: ['net-worth'], queryFn: svc.fetchNetWorth })
export const historyQuery = queryOptions({
  queryKey: ['net-worth', 'history', HISTORY_DAYS],
  queryFn: () => svc.fetchHistory(HISTORY_DAYS),
})
export const portfolioQuery = queryOptions({ queryKey: ['portfolio'], queryFn: svc.fetchPortfolio })
export const goalsQuery = queryOptions({ queryKey: ['goals'], queryFn: svc.fetchGoals })
export const templatesQuery = queryOptions({
  queryKey: ['goals', 'templates'],
  queryFn: svc.fetchTemplates,
})
export const insuranceQuery = queryOptions({ queryKey: ['insurance'], queryFn: svc.fetchInsurance })

export const useNetWorth = () => useSuspenseQuery(netWorthQuery).data
export const useHistory = () => useSuspenseQuery(historyQuery).data
export const usePortfolio = () => useSuspenseQuery(portfolioQuery).data
export const useGoals = () => useSuspenseQuery(goalsQuery).data
export const useTemplates = () => useSuspenseQuery(templatesQuery).data
export const useInsurance = () => useSuspenseQuery(insuranceQuery).data

/**
 * Create/update/delete with a toast and a refetch of everything the change affects.
 * Errors are left to the caller for forms (field messages), toasted for deletes.
 */
function useWealthMutation<V, R>(
  fn: (v: V) => Promise<R>,
  affects: QueryKey[],
  done: (v: V) => string,
  toastErrors = false,
) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: fn,
    onSuccess: (_, v) => {
      toast.success(done(v))
      return Promise.all(affects.map((queryKey) => qc.invalidateQueries({ queryKey })))
    },
    onError: toastErrors
      ? (err: unknown) =>
          toast.error(err instanceof ApiError ? err.message : 'Could not delete it. Try again.')
      : undefined,
  })
}

type Named = { id: string; name: string }
// Holdings and items change the net worth figures and today's snapshot.
const NET_WORTH: QueryKey[] = [['net-worth']]
const PORTFOLIO: QueryKey[] = [['portfolio'], ['net-worth']]

export const useCreateItem = () => useWealthMutation(svc.createItem, NET_WORTH, () => 'Added')
export const useUpdateItem = () => useWealthMutation(svc.updateItem, NET_WORTH, () => 'Saved')
export const useDeleteItem = () =>
  useWealthMutation(
    (v: Named) => svc.deleteItem(v.id),
    NET_WORTH,
    (v) => `Deleted “${v.name}”`,
    true,
  )

export const useCreateHolding = () =>
  useWealthMutation(svc.createHolding, PORTFOLIO, () => 'Holding added')
export const useUpdateHolding = () =>
  useWealthMutation(svc.updateHolding, PORTFOLIO, () => 'Holding saved')
export const useDeleteHolding = () =>
  useWealthMutation(
    (v: Named) => svc.deleteHolding(v.id),
    PORTFOLIO,
    (v) => `Deleted “${v.name}”`,
    true,
  )

export const useCreateGoal = () =>
  useWealthMutation(svc.createGoal, [['goals']], () => 'Goal added')
export const useUpdateGoal = () =>
  useWealthMutation(svc.updateGoal, [['goals']], () => 'Goal saved')
export const useDeleteGoal = () =>
  useWealthMutation(
    (v: Named) => svc.deleteGoal(v.id),
    [['goals']],
    (v) => `Deleted “${v.name}”`,
    true,
  )

export const useCreatePolicy = () =>
  useWealthMutation(svc.createPolicy, [['insurance']], () => 'Policy added')
export const useUpdatePolicy = () =>
  useWealthMutation(svc.updatePolicy, [['insurance']], () => 'Policy saved')
export const useDeletePolicy = () =>
  useWealthMutation(
    (v: Named) => svc.deletePolicy(v.id),
    [['insurance']],
    (v) => `Deleted “${v.name}”`,
    true,
  )
