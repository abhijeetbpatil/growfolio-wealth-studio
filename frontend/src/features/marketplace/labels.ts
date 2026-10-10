import type { Category, Kind, Sort } from './types'

export const KIND_LABEL: Record<Kind, string> = {
  sip: 'SIP',
  stock: 'Stocks',
  ipo: 'IPOs',
  gold: 'Gold',
  gov_bond: 'Government bonds',
  assets: 'Asset allocation',
}

export const CATEGORY_LABEL: Record<Category, string> = {
  equity: 'Equity',
  debt: 'Debt',
  hybrid: 'Hybrid',
  commodities: 'Commodities',
}

export const SORT_LABEL: Record<Sort, string> = {
  newest: 'Newest first',
  price_asc: 'Price, low to high',
  price_desc: 'Price, high to low',
  expiring: 'Ending soonest',
}

export const options = <K extends string>(labels: Record<K, string>) =>
  (Object.entries(labels) as [K, string][]).map(([value, label]) => ({ value, label }))
