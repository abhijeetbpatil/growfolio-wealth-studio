import { api, unwrap } from '@/lib/api/client'

import type { AdminQuestion, PickDraftIn, PostDraftIn } from '../types'

export const draftPost = (body: PostDraftIn) =>
  unwrap(api.POST('/api/v1/admin/ai/blog-draft', { body }))

export const draftPick = (body: PickDraftIn) =>
  unwrap(api.POST('/api/v1/admin/ai/pick-draft', { body }))

export const searchAudit = (body: AdminQuestion) =>
  unwrap(api.POST('/api/v1/admin/ai/audit-search', { body }))

export const askSales = (body: AdminQuestion) =>
  unwrap(api.POST('/api/v1/admin/ai/sales-ask', { body }))
