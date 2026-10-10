import type { AssetType, GoalPriority, GoalType, NetWorthCategory, PolicyType } from './types'

export const CATEGORY_LABEL: Record<NetWorthCategory, string> = {
  cash: 'Cash and bank balances',
  investments: 'Investments',
  retirement: 'Retirement savings (EPF, PPF, NPS)',
  real_estate: 'Property',
  vehicles: 'Vehicles',
  gold: 'Gold and jewellery',
  other_asset: 'Other assets',
  home_loan: 'Home loan',
  vehicle_loan: 'Vehicle loan',
  personal_loan: 'Personal loan',
  education_loan: 'Education loan',
  credit_card: 'Credit card dues',
  other_liability: 'Other debts',
}

export const ASSET_CATEGORIES: NetWorthCategory[] = [
  'cash',
  'investments',
  'retirement',
  'real_estate',
  'vehicles',
  'gold',
  'other_asset',
]
export const LIABILITY_CATEGORIES: NetWorthCategory[] = [
  'home_loan',
  'vehicle_loan',
  'personal_loan',
  'education_loan',
  'credit_card',
  'other_liability',
]

export const ASSET_TYPE_LABEL: Record<AssetType, string> = {
  mutual_fund: 'Mutual funds',
  stock: 'Stocks',
  fixed_deposit: 'Fixed deposits',
  ppf_nps: 'PPF and NPS',
  bond: 'Bonds',
  gold: 'Gold',
  real_estate: 'Property',
  reit: 'REITs',
  ulip: 'ULIPs',
  crypto: 'Crypto',
  other: 'Other',
}

export const GOAL_TYPE_LABEL: Record<GoalType, string> = {
  emergency_fund: 'Emergency fund',
  retirement: 'Retirement',
  child_education: 'Child’s education',
  house: 'Home',
  car: 'Car',
  marriage: 'Wedding',
  travel: 'Travel',
  wealth_building: 'Wealth building',
  other: 'Other',
}

export const PRIORITY_LABEL: Record<GoalPriority, string> = {
  high: 'High',
  medium: 'Medium',
  low: 'Low',
}

export const POLICY_TYPE_LABEL: Record<PolicyType, string> = {
  life: 'Life (term)',
  health: 'Health',
  accident: 'Personal accident',
  vehicle: 'Vehicle',
}

export const options = <K extends string>(labels: Record<K, string>, keys?: K[]) =>
  (keys ?? (Object.keys(labels) as K[])).map((value) => ({ value, label: labels[value] }))
