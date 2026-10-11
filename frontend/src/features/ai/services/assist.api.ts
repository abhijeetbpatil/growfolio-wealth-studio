import { api, unwrap } from '@/lib/api/client'

import type { AdminQuestion, PickDraftIn, PostDraftIn, Question, WhatIfIn } from '../types'

export const draftPost = (body: PostDraftIn) =>
  unwrap(api.POST('/api/v1/admin/ai/blog-draft', { body }))

export const draftPick = (body: PickDraftIn) =>
  unwrap(api.POST('/api/v1/admin/ai/pick-draft', { body }))

export const searchAudit = (body: AdminQuestion) =>
  unwrap(api.POST('/api/v1/admin/ai/audit-search', { body }))

export const askSales = (body: AdminQuestion) =>
  unwrap(api.POST('/api/v1/admin/ai/sales-ask', { body }))

export const suggestFaqs = (tenant?: string) =>
  unwrap(api.POST('/api/v1/admin/ai/faq-suggestions', { params: { query: { tenant_id: tenant } } }))

// ---- For members
export const askHelp = (body: Question) => unwrap(api.POST('/api/v1/ai/help', { body }))

export const routeCalculator = (body: Question) =>
  unwrap(api.POST('/api/v1/ai/calculators/route', { body }))

export const whatIf = (body: WhatIfIn) => unwrap(api.POST('/api/v1/ai/what-if', { body }))
