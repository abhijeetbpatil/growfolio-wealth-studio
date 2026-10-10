import { queryOptions, useMutation, useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'

import { ApiError } from '@/lib/api/client'

import * as svc from '../services/marketplace.api'
import type { BrowseFilters } from '../types'

export const shelvesQuery = queryOptions({
  queryKey: ['marketplace', 'shelves'],
  queryFn: svc.fetchShelves,
  staleTime: 5 * 60_000,
})
export const picksQuery = (f: BrowseFilters) =>
  queryOptions({ queryKey: ['marketplace', 'picks', f], queryFn: () => svc.fetchPicks(f) })
export const pickQuery = (id: string) =>
  queryOptions({ queryKey: ['marketplace', 'pick', id], queryFn: () => svc.fetchPick(id) })
/** The cart priced with `coupon` ('' for none). The server re-prices on every read. */
export const cartQuery = (coupon = '') =>
  queryOptions({
    queryKey: ['marketplace', 'cart', coupon],
    queryFn: () => svc.fetchCart(coupon || undefined),
  })
export const purchasesQuery = (page: number) =>
  queryOptions({
    queryKey: ['marketplace', 'purchases', page],
    queryFn: () => svc.fetchPurchases(page),
  })

export function useCartToggle() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ id, add }: { id: string; add: boolean; title: string }) =>
      add ? svc.addToCart(id) : svc.removeFromCart(id),
    onSuccess: (_, v) => {
      toast.success(
        v.add ? `Added “${v.title}” to your cart` : `Removed “${v.title}” from your cart`,
      )
      return qc.invalidateQueries({ queryKey: ['marketplace'] })
    },
    onError: (err: unknown) =>
      toast.error(err instanceof ApiError ? err.message : 'Could not update your cart. Try again.'),
  })
}

/** Errors are left to the cart page: a changed price or a short wallet each need their own message. */
export function useCheckout() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (v: { coupon: string | null; total: string; key: string }) =>
      svc.checkout({ coupon_code: v.coupon, expected_total: v.total }, v.key),
    onSettled: () =>
      Promise.all([
        qc.invalidateQueries({ queryKey: ['marketplace'] }),
        qc.invalidateQueries({ queryKey: ['wallet'] }),
      ]),
  })
}
