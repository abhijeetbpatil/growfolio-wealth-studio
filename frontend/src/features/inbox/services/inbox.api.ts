import { api, unwrap } from '@/lib/api/client'

import type { Inbox } from '../types'

const one = (id: string) => ({ params: { path: { notification_id: id } } })

export const fetchInbox = (): Promise<Inbox> => unwrap(api.GET('/api/v1/inbox'))
export const markRead = (id: string): Promise<void> =>
  unwrap(api.POST('/api/v1/inbox/{notification_id}/read', one(id)))
export const markAllRead = (): Promise<void> => unwrap(api.POST('/api/v1/inbox/read-all'))
export const dismiss = (id: string): Promise<void> =>
  unwrap(api.POST('/api/v1/inbox/{notification_id}/dismiss', one(id)))
export const setWeeklyDigest = (on: boolean): Promise<{ weekly_digest: boolean }> =>
  unwrap(api.PUT('/api/v1/inbox/settings', { body: { weekly_digest: on } }))
