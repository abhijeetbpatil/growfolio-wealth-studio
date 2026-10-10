import { api, unwrap } from '@/lib/api/client'

import type {
  Goal,
  GoalCreate,
  GoalTemplate,
  GoalUpdate,
  Holding,
  HoldingCreate,
  HoldingUpdate,
  Insurance,
  ItemCreate,
  ItemUpdate,
  NetWorth,
  NetWorthItem,
  Policy,
  PolicyCreate,
  PolicyUpdate,
  Portfolio,
  Snapshot,
} from '../types'

type Edit<T> = { id: string; body: T }

// ---- Net worth
export const fetchNetWorth = (): Promise<NetWorth> => unwrap(api.GET('/api/v1/net-worth'))
export const fetchHistory = (days: number): Promise<Snapshot[]> =>
  unwrap(api.GET('/api/v1/net-worth/history', { params: { query: { days } } }))
export const createItem = (body: ItemCreate): Promise<NetWorthItem> =>
  unwrap(api.POST('/api/v1/net-worth/items', { body }))
export const updateItem = ({ id, body }: Edit<ItemUpdate>): Promise<NetWorthItem> =>
  unwrap(
    api.PATCH('/api/v1/net-worth/items/{item_id}', { params: { path: { item_id: id } }, body }),
  )
export const deleteItem = (id: string): Promise<void> =>
  unwrap(api.DELETE('/api/v1/net-worth/items/{item_id}', { params: { path: { item_id: id } } }))

// ---- Portfolio
export const fetchPortfolio = (): Promise<Portfolio> => unwrap(api.GET('/api/v1/portfolio'))
export const createHolding = (body: HoldingCreate): Promise<Holding> =>
  unwrap(api.POST('/api/v1/portfolio/holdings', { body }))
export const updateHolding = ({ id, body }: Edit<HoldingUpdate>): Promise<Holding> =>
  unwrap(
    api.PATCH('/api/v1/portfolio/holdings/{holding_id}', {
      params: { path: { holding_id: id } },
      body,
    }),
  )
export const deleteHolding = (id: string): Promise<void> =>
  unwrap(
    api.DELETE('/api/v1/portfolio/holdings/{holding_id}', { params: { path: { holding_id: id } } }),
  )

// ---- Goals
export const fetchGoals = (): Promise<Goal[]> => unwrap(api.GET('/api/v1/goals'))
export const fetchTemplates = (): Promise<GoalTemplate[]> =>
  unwrap(api.GET('/api/v1/goals/templates'))
export const createGoal = (body: GoalCreate): Promise<Goal> =>
  unwrap(api.POST('/api/v1/goals', { body }))
export const updateGoal = ({ id, body }: Edit<GoalUpdate>): Promise<Goal> =>
  unwrap(api.PATCH('/api/v1/goals/{goal_id}', { params: { path: { goal_id: id } }, body }))
export const deleteGoal = (id: string): Promise<void> =>
  unwrap(api.DELETE('/api/v1/goals/{goal_id}', { params: { path: { goal_id: id } } }))

// ---- Insurance
export const fetchInsurance = (): Promise<Insurance> => unwrap(api.GET('/api/v1/insurance'))
export const createPolicy = (body: PolicyCreate): Promise<Policy> =>
  unwrap(api.POST('/api/v1/insurance/policies', { body }))
export const updatePolicy = ({ id, body }: Edit<PolicyUpdate>): Promise<Policy> =>
  unwrap(
    api.PATCH('/api/v1/insurance/policies/{policy_id}', {
      params: { path: { policy_id: id } },
      body,
    }),
  )
export const deletePolicy = (id: string): Promise<void> =>
  unwrap(
    api.DELETE('/api/v1/insurance/policies/{policy_id}', { params: { path: { policy_id: id } } }),
  )
