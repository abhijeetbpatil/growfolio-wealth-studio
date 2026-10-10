import { api, unwrap } from '@/lib/api/client'

import type { CalcResult, Inputs, PlanCreate, PlanUpdate } from '../types'

export const fetchCatalogue = () => unwrap(api.GET('/api/v1/calculators'))

/** Every calculator has its own typed route; the UI drives them generically from the catalogue. */
export const calculate = (key: string, inputs: Inputs, signal?: AbortSignal): Promise<CalcResult> =>
  unwrap(
    api.POST(`/api/v1/calculators/${key}` as '/api/v1/calculators/sip', {
      body: inputs as never,
      signal,
    }),
  )

export const listPlans = () =>
  unwrap(api.GET('/api/v1/saved-plans', { params: { query: { limit: 100 } } }))

export const fetchPlan = (id: string) =>
  unwrap(api.GET('/api/v1/saved-plans/{plan_id}', { params: { path: { plan_id: id } } }))

export const createPlan = (body: PlanCreate) => unwrap(api.POST('/api/v1/saved-plans', { body }))

export const updatePlan = (id: string, body: PlanUpdate) =>
  unwrap(api.PATCH('/api/v1/saved-plans/{plan_id}', { params: { path: { plan_id: id } }, body }))

export const deletePlan = (id: string) =>
  unwrap(api.DELETE('/api/v1/saved-plans/{plan_id}', { params: { path: { plan_id: id } } }))
