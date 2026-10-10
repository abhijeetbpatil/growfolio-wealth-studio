import { describe, expect, it } from 'vitest'

import { pickStatus } from './status'

describe('pickStatus', () => {
  const pick = { is_active: true, published_on: '2026-10-01', expires_on: '2026-10-31' }

  it('is live from the publish date through the expiry date', () => {
    expect(pickStatus(pick, '2026-10-01')).toBe('live')
    expect(pickStatus(pick, '2026-10-31')).toBe('live')
  })

  it('is scheduled before, ended after, and hidden when switched off', () => {
    expect(pickStatus(pick, '2026-09-30')).toBe('scheduled')
    expect(pickStatus(pick, '2026-11-01')).toBe('expired')
    expect(pickStatus({ ...pick, is_active: false }, '2026-10-10')).toBe('hidden')
  })
})
