import { queryOptions } from '@tanstack/react-query'

import * as svc from '../services/admin-console.api'
import type { AuditFilters } from '../types'

export const auditQuery = (f: AuditFilters, size?: number) =>
  queryOptions({ queryKey: ['admin', 'audit', f, size], queryFn: () => svc.fetchAudit(f, size) })

export const auditActionsQuery = (tenant?: string) =>
  queryOptions({
    queryKey: ['admin', 'audit', 'actions', tenant ?? null],
    queryFn: () => svc.fetchAuditActions(tenant),
  })

export const usageQuery = (days: number, tenant?: string) =>
  queryOptions({
    queryKey: ['admin', 'ai-usage', days, tenant ?? null],
    queryFn: () => svc.fetchUsage(days, tenant),
  })
