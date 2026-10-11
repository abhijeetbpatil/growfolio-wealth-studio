import type { components } from '@/lib/api/schema'

type S = components['schemas']

export type Inbox = S['InboxOut']
export type Notification = S['NotificationOut']
export type NudgeArea = Exclude<Notification['area'], 'digest'>
