import { isoDay } from '@/features/wealth/forms'

export type PickStatus = 'hidden' | 'scheduled' | 'expired' | 'live'

export const STATUS_LABEL: Record<PickStatus, string> = {
  live: 'On sale',
  scheduled: 'Scheduled',
  expired: 'Ended',
  hidden: 'Hidden',
}

/** Whether shoppers can see a pick today. The server decides for real; this is for the admin list. */
export function pickStatus(
  p: { is_active: boolean; published_on: string; expires_on: string },
  today = isoDay(new Date()),
): PickStatus {
  if (!p.is_active) return 'hidden'
  if (today < p.published_on) return 'scheduled'
  if (today > p.expires_on) return 'expired'
  return 'live'
}
