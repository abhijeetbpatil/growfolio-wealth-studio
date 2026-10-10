import type { components } from '@/lib/api/schema'

export type Me = components['schemas']['MeOut']
export type RegisterInput = components['schemas']['RegisterRequest']
export type Permission = Me['permissions'][number]
