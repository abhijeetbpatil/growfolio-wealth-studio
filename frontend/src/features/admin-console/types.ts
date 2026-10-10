import type { components } from '@/lib/api/schema'

type S = components['schemas']

export type AuditRow = S['AuditRow']
export type AuditPage = S['AuditPage']
export type Usage = S['UsageOut']
export type UsageLine = S['UsageLine']
export type UsageDay = S['UsageDay']

export interface AuditFilters {
  tenant?: string
  action?: string
  actor?: string
  ref?: string
  start?: string
  end?: string
  page: number
}
