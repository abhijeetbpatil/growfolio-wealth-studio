import { api, unwrap } from '@/lib/api/client'

import type { TaxComputeIn, TaxPlan, TaxPlanIn, TaxReport, TaxYear } from '../types'

const year = (fy: string) => ({ params: { path: { financial_year: fy } } })

export const fetchYears = (): Promise<TaxYear[]> => unwrap(api.GET('/api/v1/tax/years'))
export const computeTax = (body: TaxComputeIn, signal?: AbortSignal): Promise<TaxReport> =>
  unwrap(api.POST('/api/v1/tax/compute', { body, signal }))
export const fetchPlan = (fy: string): Promise<TaxPlan> =>
  unwrap(api.GET('/api/v1/tax/plans/{financial_year}', year(fy)))
export const savePlan = ({ fy, body }: { fy: string; body: TaxPlanIn }): Promise<TaxPlan> =>
  unwrap(api.PUT('/api/v1/tax/plans/{financial_year}', { ...year(fy), body }))
export const deletePlan = (fy: string): Promise<void> =>
  unwrap(api.DELETE('/api/v1/tax/plans/{financial_year}', year(fy)))
