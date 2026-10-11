import { api, unwrap } from '@/lib/api/client'

import type { Explanation, Subject } from '../types'

export const explain = (body: Subject): Promise<Explanation> =>
  unwrap(api.POST('/api/v1/ai/explain', { body }))
