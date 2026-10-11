import type { components } from '@/lib/api/schema'

type S = components['schemas']

export type AuditRow = S['AuditRow']
export type AuditPage = S['AuditPage']
export type Operations = S['OperationsOut']
export type FeatureOperations = S['FeatureOperations']
export type AISettings = S['AISettingsOut']
export type AISettingsInput = S['AISettingsIn']
export type FeatureSettingInput = S['FeatureSettingIn']

export interface AuditFilters {
  tenant?: string
  action?: string
  actor?: string
  ref?: string
  start?: string
  end?: string
  page: number
}
