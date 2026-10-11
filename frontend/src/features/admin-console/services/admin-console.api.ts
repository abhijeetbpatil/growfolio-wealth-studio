import { api, unwrap } from '@/lib/api/client'

import type { AISettingsInput, AuditFilters, FeatureSettingInput } from '../types'

export const AUDIT_PAGE_SIZE = 50

export const fetchAudit = ({ tenant, page, ...f }: AuditFilters, size = AUDIT_PAGE_SIZE) =>
  unwrap(
    api.GET('/api/v1/admin/audit', {
      params: {
        query: {
          tenant_id: tenant,
          action: f.action || undefined,
          actor: f.actor || undefined,
          ref: f.ref || undefined,
          start: f.start || undefined,
          end: f.end || undefined,
          limit: size,
          offset: page * size,
        },
      },
    }),
  )

export const fetchAuditActions = (tenant?: string) =>
  unwrap(api.GET('/api/v1/admin/audit/actions', { params: { query: { tenant_id: tenant } } }))

export const fetchOperations = (days: number, tenant?: string) =>
  unwrap(api.GET('/api/v1/admin/ai/operations', { params: { query: { days, tenant_id: tenant } } }))

export const saveAiSettings = (body: AISettingsInput) =>
  unwrap(api.PUT('/api/v1/admin/ai/settings', { body }))

export const saveFeature = (key: string, body: FeatureSettingInput) =>
  unwrap(api.PUT('/api/v1/admin/ai/features/{key}', { params: { path: { key } }, body }))
