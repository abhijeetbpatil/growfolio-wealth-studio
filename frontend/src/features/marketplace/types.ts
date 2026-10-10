import type { components } from '@/lib/api/schema'

type S = components['schemas']

export type Kind = S['RecommendationKind']
export type Category = S['Category']
export type Shelf = S['TypeOut']
export type ShelfInput = S['TypeCreate']
export type Pick = S['RecommendationCard']
export type PickPage = S['CardPage']
export type PickDetail = S['RecommendationDetail']
export type Cart = S['CartOut']
export type Order = S['OrderOut']
export type OrderPage = S['OrderPage']

export type AdminPick = S['RecommendationAdmin']
export type AdminPickPage = S['RecommendationAdminPage']
export type PickInput = S['RecommendationCreate']
export type Coupon = S['CouponOut']
export type CouponPage = S['CouponPage']
export type CouponInput = S['CouponCreate']
export type CouponPatch = S['CouponUpdate']
export type SalesReport = S['SalesReport']
export type SalePage = S['SalePage']

export const SORTS = ['newest', 'price_asc', 'price_desc', 'expiring'] as const
export type Sort = (typeof SORTS)[number]

export interface BrowseFilters {
  shelf?: string
  category?: Category
  q?: string
  sort?: Sort
  page?: number
}
