import { api, unwrap } from '@/lib/api/client'

import type { BrowseFilters, Cart, CouponInput, CouponPatch, PickInput, ShelfInput } from '../types'

export const PAGE_SIZE = 24
export const ADMIN_PAGE_SIZE = 25

const path = (id: string) => ({ params: { path: { rec_id: id } } })

// ---- Shopping
export const fetchShelves = () => unwrap(api.GET('/api/v1/marketplace/types'))

export const fetchPicks = ({ shelf, category, q, sort, page = 0 }: BrowseFilters) =>
  unwrap(
    api.GET('/api/v1/marketplace/recommendations', {
      params: {
        query: { type_id: shelf, category, q, sort, limit: PAGE_SIZE, offset: page * PAGE_SIZE },
      },
    }),
  )

export const fetchPick = (id: string) =>
  unwrap(api.GET('/api/v1/marketplace/recommendations/{rec_id}', path(id)))

export const fetchCart = (coupon?: string): Promise<Cart> =>
  unwrap(api.GET('/api/v1/marketplace/cart', { params: { query: { coupon } } }))

export const addToCart = (id: string) =>
  unwrap(api.PUT('/api/v1/marketplace/cart/{rec_id}', path(id)))
export const removeFromCart = (id: string) =>
  unwrap(api.DELETE('/api/v1/marketplace/cart/{rec_id}', path(id)))

export const checkout = (
  body: { coupon_code: string | null; expected_total: string },
  key: string,
) =>
  unwrap(
    api.POST('/api/v1/marketplace/checkout', {
      params: { header: { 'Idempotency-Key': key } },
      body,
    }),
  )

export const fetchPurchases = (page: number) =>
  unwrap(
    api.GET('/api/v1/marketplace/purchases', {
      params: { query: { limit: ADMIN_PAGE_SIZE, offset: page * ADMIN_PAGE_SIZE } },
    }),
  )

// ---- Catalogue admin. `tenant` only matters for super admins; the API ignores it for everyone else.
const scope = (tenant?: string) => ({ params: { query: { tenant_id: tenant } } })

export const adminShelves = (tenant?: string) =>
  unwrap(api.GET('/api/v1/admin/marketplace/types', scope(tenant)))
export const createShelf = ({ tenant, body }: { tenant?: string; body: ShelfInput }) =>
  unwrap(api.POST('/api/v1/admin/marketplace/types', { ...scope(tenant), body }))
export const updateShelf = ({ id, body }: { id: string; body: Partial<ShelfInput> }) =>
  unwrap(
    api.PATCH('/api/v1/admin/marketplace/types/{type_id}', {
      params: { path: { type_id: id } },
      body,
    }),
  )
export const deleteShelf = (id: string) =>
  unwrap(
    api.DELETE('/api/v1/admin/marketplace/types/{type_id}', { params: { path: { type_id: id } } }),
  )

export const adminPicks = (f: { tenant?: string; shelf?: string; q?: string; page: number }) =>
  unwrap(
    api.GET('/api/v1/admin/marketplace/recommendations', {
      params: {
        query: {
          tenant_id: f.tenant,
          type_id: f.shelf,
          q: f.q || undefined,
          limit: ADMIN_PAGE_SIZE,
          offset: f.page * ADMIN_PAGE_SIZE,
        },
      },
    }),
  )
export const createPick = ({ tenant, body }: { tenant?: string; body: PickInput }) =>
  unwrap(api.POST('/api/v1/admin/marketplace/recommendations', { ...scope(tenant), body }))
export const updatePick = ({ id, body }: { id: string; body: Partial<PickInput> }) =>
  unwrap(api.PATCH('/api/v1/admin/marketplace/recommendations/{rec_id}', { ...path(id), body }))
export const deletePick = (id: string) =>
  unwrap(api.DELETE('/api/v1/admin/marketplace/recommendations/{rec_id}', path(id)))

export const adminCoupons = (f: { tenant?: string; q?: string; page: number }) =>
  unwrap(
    api.GET('/api/v1/admin/marketplace/coupons', {
      params: {
        query: {
          tenant_id: f.tenant,
          q: f.q || undefined,
          limit: ADMIN_PAGE_SIZE,
          offset: f.page * ADMIN_PAGE_SIZE,
        },
      },
    }),
  )
export const createCoupon = ({ tenant, body }: { tenant?: string; body: CouponInput }) =>
  unwrap(api.POST('/api/v1/admin/marketplace/coupons', { ...scope(tenant), body }))
export const updateCoupon = ({ id, body }: { id: string; body: CouponPatch }) =>
  unwrap(
    api.PATCH('/api/v1/admin/marketplace/coupons/{coupon_id}', {
      params: { path: { coupon_id: id } },
      body,
    }),
  )
export const deleteCoupon = (id: string) =>
  unwrap(
    api.DELETE('/api/v1/admin/marketplace/coupons/{coupon_id}', {
      params: { path: { coupon_id: id } },
    }),
  )

// ---- Sales
export interface SalesRange {
  tenant?: string
  start?: string
  end?: string
}

export const fetchSales = (r: SalesRange) =>
  unwrap(
    api.GET('/api/v1/admin/sales', {
      params: { query: { tenant_id: r.tenant, start: r.start, end: r.end } },
    }),
  )

export const fetchSaleOrders = (r: SalesRange & { q?: string; page: number }) =>
  unwrap(
    api.GET('/api/v1/admin/sales/orders', {
      params: {
        query: {
          tenant_id: r.tenant,
          start: r.start,
          end: r.end,
          q: r.q || undefined,
          limit: ADMIN_PAGE_SIZE,
          offset: r.page * ADMIN_PAGE_SIZE,
        },
      },
    }),
  )
