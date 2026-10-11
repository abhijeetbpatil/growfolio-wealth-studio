import { queryOptions, useMutation, useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'

import { ApiError } from '@/lib/api/client'

import * as svc from '../services/admin-console.api'
import type { AISettingsInput, AuditFilters, FeatureSettingInput } from '../types'

export const auditQuery = (f: AuditFilters, size?: number) =>
  queryOptions({ queryKey: ['admin', 'audit', f, size], queryFn: () => svc.fetchAudit(f, size) })

export const auditActionsQuery = (tenant?: string) =>
  queryOptions({
    queryKey: ['admin', 'audit', 'actions', tenant ?? null],
    queryFn: () => svc.fetchAuditActions(tenant),
  })

export const operationsQuery = (days: number, tenant?: string) =>
  queryOptions({
    queryKey: ['admin', 'ai-operations', days, tenant ?? null],
    queryFn: () => svc.fetchOperations(days, tenant),
  })

const onError = (err: unknown) =>
  toast.error(err instanceof ApiError ? err.message : 'Could not save the change. Try again.')

export function useSaveAiSettings() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (body: AISettingsInput) => svc.saveAiSettings(body),
    onSuccess: () => {
      toast.success('AI settings saved')
      return qc.invalidateQueries({ queryKey: ['admin', 'ai-operations'] })
    },
    onError,
  })
}

export function useSaveFeature() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ key, body }: { key: string; label: string; body: FeatureSettingInput }) =>
      svc.saveFeature(key, body),
    onSuccess: (_, { label }) => {
      toast.success(`${label} saved`)
      return qc.invalidateQueries({ queryKey: ['admin', 'ai-operations'] })
    },
    onError,
  })
}
