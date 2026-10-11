import { screen } from '@testing-library/react'

import * as access from '@/features/ai/services/access.api'
import type { FeatureAccess } from '@/features/ai/types'
import { renderWithRouter } from '@/test/render'

import type { Insights } from '../types'
import { InsightsPanel } from './InsightsPanel'

vi.mock('@/features/ai/services/access.api')

const summary: FeatureAccess = {
  key: 'insights.refresh',
  label: 'AI summary',
  audience: 'user',
  allowed: true,
  reason: null,
  message: null,
  price_inr: '2.00',
}

function mockAccess(feature: Partial<FeatureAccess> = {}) {
  vi.mocked(access.fetchAccess).mockResolvedValue({
    balance_inr: '0.00',
    disclaimer: 'Not investment advice.',
    features: [{ ...summary, ...feature }],
  })
  vi.mocked(access.postEvent).mockResolvedValue(undefined)
}

beforeEach(() => mockAccess())

const base: Insights = {
  source: 'rules',
  headline: '1 thing needs your attention',
  summary: 'Start with the first item.',
  items: [
    {
      area: 'emergency_fund',
      tone: 'act',
      title: 'Build your emergency fund',
      detail: 'Cash covers 2 months.',
      action: 'net_worth',
    },
    {
      area: 'goals',
      tone: 'good',
      title: 'Goals on track',
      detail: 'Keep going.',
      action: 'goals',
    },
  ],
  generated_at: '2026-10-10T08:00:00Z',
  stale: false,
  refreshing: false,
  ai_enabled: false,
  disclaimer: 'Not investment advice.',
}

describe('InsightsPanel', () => {
  it('names each tone in words and links to where to act', async () => {
    await renderWithRouter(<InsightsPanel insights={base} />)
    expect(screen.getByText('Needs action')).toBeInTheDocument()
    expect(screen.getByText('Going well')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Open net worth' })).toHaveAttribute(
      'href',
      '/net-worth',
    )
    expect(screen.getByText('Not investment advice.')).toBeInTheDocument()
  })

  it('offers no AI refresh when AI is off', async () => {
    await renderWithRouter(<InsightsPanel insights={base} />)
    expect(screen.queryByRole('button')).not.toBeInTheDocument()
    expect(screen.getByText('Based on your figures as they are now.')).toBeInTheDocument()
  })

  it('says when an AI summary is out of date, and disables refresh while one is written', async () => {
    const { unmount } = await renderWithRouter(
      <InsightsPanel insights={{ ...base, source: 'ai', ai_enabled: true, stale: true }} />,
    )
    expect(screen.getByText(/Your figures have changed since\./)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Refresh summary' })).toBeEnabled()
    unmount()

    await renderWithRouter(
      <InsightsPanel insights={{ ...base, source: 'ai', ai_enabled: true, refreshing: true }} />,
    )
    expect(screen.getByRole('button', { name: 'Refresh summary' })).toBeDisabled()
    expect(screen.getByText(/Writing a fresh summary/)).toBeInTheDocument()
  })

  it('keeps the summary visible but asks for money before an AI refresh', async () => {
    mockAccess({ allowed: false, reason: 'top_up', message: 'Add money.' })
    await renderWithRouter(<InsightsPanel insights={{ ...base, ai_enabled: true }} />)
    expect(await screen.findByRole('link', { name: 'Add money to your wallet' })).toHaveAttribute(
      'href',
      '/wallet',
    )
    expect(screen.getByText(/An AI summary costs/)).toHaveTextContent('₹2')
    expect(screen.queryByRole('button', { name: 'Get an AI summary' })).not.toBeInTheDocument()
    expect(screen.getByText('Build your emergency fund')).toBeInTheDocument()
  })
})
