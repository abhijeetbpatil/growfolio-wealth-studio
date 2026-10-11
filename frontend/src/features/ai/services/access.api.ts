import { api, unwrap } from '@/lib/api/client'

import type { AIAccess, AIEventName } from '../types'

export const fetchAccess = (): Promise<AIAccess> => unwrap(api.GET('/api/v1/ai/access'))

export const postEvent = (feature: string, event: AIEventName, ref_id?: string) =>
  unwrap(api.POST('/api/v1/ai/events', { body: { feature, event, ref_id } }))
