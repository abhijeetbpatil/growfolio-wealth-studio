import type { components } from '@/lib/api/schema'

type S = components['schemas']

export type AdminUser = S['UserOut']
export type UserPage = S['UserPage']
export type RoleInfo = S['RoleOut']
export type RoleInput = S['RoleIn']
export type PermissionInfo = S['PermissionOut']
export type PermissionKey = S['Permission']
