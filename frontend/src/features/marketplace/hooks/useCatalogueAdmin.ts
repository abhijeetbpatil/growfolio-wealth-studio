import { queryOptions, useMutation, useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'

import { ApiError } from '@/lib/api/client'

import * as svc from '../services/marketplace.api'
import type { CouponInput, CouponPatch, PickInput, ShelfInput } from '../types'

export const adminShelvesQuery = (tenant?: string) =>
  queryOptions({
    queryKey: ['admin', 'catalogue', 'shelves', tenant ?? null],
    queryFn: () => svc.adminShelves(tenant),
  })
export const adminPicksQuery = (f: Parameters<typeof svc.adminPicks>[0]) =>
  queryOptions({ queryKey: ['admin', 'catalogue', 'picks', f], queryFn: () => svc.adminPicks(f) })
export const adminCouponsQuery = (f: Parameters<typeof svc.adminCoupons>[0]) =>
  queryOptions({
    queryKey: ['admin', 'catalogue', 'coupons', f],
    queryFn: () => svc.adminCoupons(f),
  })

/**
 * Saves and deletes refresh the admin lists and the shop, which shows the same rows.
 * Form errors are left to the form; delete errors (e.g. "already sold") are toasted.
 */
function useCatalogueMutation<V, R>(
  fn: (v: V) => Promise<R>,
  done: (v: V) => string,
  toasts = false,
) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: fn,
    onSuccess: (_, v) => {
      toast.success(done(v))
      return Promise.all([
        qc.invalidateQueries({ queryKey: ['admin', 'catalogue'] }),
        qc.invalidateQueries({ queryKey: ['marketplace'] }),
      ])
    },
    onError: toasts
      ? (err: unknown) =>
          toast.error(err instanceof ApiError ? err.message : 'Could not delete it. Try again.')
      : undefined,
  })
}

type Save<T> = { id: string | null; tenant?: string; body: T }
type Named = { id: string; name: string }

export const useSaveShelf = () =>
  useCatalogueMutation(
    (v: Save<ShelfInput>) =>
      v.id ? svc.updateShelf({ id: v.id, body: v.body }) : svc.createShelf(v),
    (v) => `Saved shelf “${v.body.name}”`,
  )
export const useDeleteShelf = () =>
  useCatalogueMutation(
    (v: Named) => svc.deleteShelf(v.id),
    (v) => `Deleted shelf “${v.name}”`,
    true,
  )

export const useSavePick = () =>
  useCatalogueMutation(
    (v: Save<PickInput>) => (v.id ? svc.updatePick({ id: v.id, body: v.body }) : svc.createPick(v)),
    (v) => `Saved “${v.body.title}”`,
  )
export const useDeletePick = () =>
  useCatalogueMutation(
    (v: Named) => svc.deletePick(v.id),
    (v) => `Deleted “${v.name}”`,
    true,
  )

export const useSaveCoupon = () =>
  useCatalogueMutation(
    (v: { id: null; tenant?: string; body: CouponInput } | { id: string; body: CouponPatch }) =>
      v.id === null ? svc.createCoupon(v) : svc.updateCoupon(v),
    () => 'Coupon saved',
  )
export const useDeleteCoupon = () =>
  useCatalogueMutation(
    (v: Named) => svc.deleteCoupon(v.id),
    (v) => `Deleted coupon ${v.name}`,
    true,
  )
