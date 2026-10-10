import { api, unwrap } from '@/lib/api/client'

import type { Profile, ProfileUpdate } from '../types'

export const fetchProfile = (): Promise<Profile> => unwrap(api.GET('/api/v1/profile'))

export const updateProfile = (body: ProfileUpdate): Promise<Profile> =>
  unwrap(api.PATCH('/api/v1/profile', { body }))
