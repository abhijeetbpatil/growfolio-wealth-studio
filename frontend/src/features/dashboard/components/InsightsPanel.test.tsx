import { screen } from '@testing-library/react'

import { renderWithRouter } from '@/test/render'

import type { Insights } from '../types'
import { InsightsPanel } from './InsightsPanel'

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
})
