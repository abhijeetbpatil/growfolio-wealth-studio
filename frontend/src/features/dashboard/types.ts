import type { components } from '@/lib/api/schema'

type S = components['schemas']

export type Dashboard = S['DashboardOut']
export type CoverLine = S['CoverLine']
export type Insights = S['InsightsOut']
export type Insight = S['InsightItemOut']
export type Tone = Insight['tone']
