import type { components } from '@/lib/api/schema'

type S = components['schemas']

export type NetWorth = S['NetWorthOut']
export type NetWorthItem = S['ItemOut']
export type ItemCreate = S['ItemCreate']
export type ItemUpdate = S['ItemUpdate']
export type Snapshot = S['SnapshotOut']
export type NetWorthCategory = S['NetWorthCategory']
export type ItemKind = S['ItemKind']

export type Portfolio = S['PortfolioOut']
export type Holding = S['HoldingOut']
export type HoldingCreate = S['HoldingCreate']
export type HoldingUpdate = S['HoldingUpdate']
export type AssetType = S['AssetType']
export type Insight = S['InsightOut']

export type Goal = S['GoalOut']
export type GoalCreate = S['GoalCreate']
export type GoalUpdate = S['GoalUpdate']
export type GoalTemplate = S['GoalTemplateOut']
export type GoalType = S['GoalType']
export type GoalPriority = S['GoalPriority']
export type GoalStatus = Goal['status']

export type Insurance = S['InsuranceOut']
export type Policy = S['PolicyOut']
export type PolicyCreate = S['PolicyCreate']
export type PolicyUpdate = S['PolicyUpdate']
export type PolicyType = S['PolicyType']
export type Cover = S['CoverOut']
