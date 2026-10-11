import * as access from '@/features/ai/services/access.api'
import type { FeatureAccess } from '@/features/ai/types'

/** Grants AI features in a test. The test file must `vi.mock('@/features/ai/services/access.api')`. */
export function mockAiAccess(...features: (Partial<FeatureAccess> & { key: string })[]) {
  vi.mocked(access.fetchAccess).mockResolvedValue({
    balance_inr: '0',
    disclaimer: '',
    features: features.map((f) => ({
      label: f.key,
      audience: 'admin',
      allowed: true,
      reason: null,
      message: null,
      price_inr: '0',
      ...f,
    })),
  })
  vi.mocked(access.postEvent).mockResolvedValue(undefined)
}
