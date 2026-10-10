import type { components } from '@/lib/api/schema'

type S = components['schemas']

export type Tenant = S['TenantRow']
export type TenantPage = S['TenantPage']
export type TenantInput = S['TenantCreate']
export type TenantPatch = S['TenantUpdate']
