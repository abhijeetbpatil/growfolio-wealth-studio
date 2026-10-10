import { api, unwrap } from '@/lib/api/client'

import type { Dashboard, Insights } from '../types'

export const fetchDashboard = (): Promise<Dashboard> => unwrap(api.GET('/api/v1/dashboard'))
export const fetchInsights = (): Promise<Insights> => unwrap(api.GET('/api/v1/ai/insights'))
export const refreshInsights = (): Promise<Insights> =>
  unwrap(api.POST('/api/v1/ai/insights/refresh'))
