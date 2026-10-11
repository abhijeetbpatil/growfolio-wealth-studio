import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'

import * as access from '@/features/ai/services/access.api'
import { mockAiAccess } from '@/test/ai'
import { renderWithRouter } from '@/test/render'

import * as svc from '../services/explain.api'
import type { Explanation } from '../types'
import { ExplainPanel } from './ExplainPanel'

vi.mock('@/features/ai/services/access.api')
vi.mock('../services/explain.api')

const result: Explanation = {
  feature: 'explain.net_worth',
  title: 'Your net worth',
  summary: 'It fell because your home loan grew.',
  steps: ['You owe more on the home loan.'],
  caveats: ['Values are as you last entered them.'],
  drivers: [
    { label: 'Compared with', value: '2026-09-01', kind: 'date' },
    { label: 'Net worth now', value: '3950000.00', kind: 'inr' },
    { label: 'Change in net worth', value: '-20000.00', kind: 'inr' },
    { label: 'Gain or loss %', value: '-3.5', kind: 'pct' },
  ],
  unverified: ['7,77,777'],
  usage_id: 'u1',
  cached: false,
  charged_inr: '1.00',
  disclaimer: 'Not investment advice.',
}

describe('ExplainPanel', () => {
  it('is not there when AI is off', async () => {
    mockAiAccess({ key: 'explain.net_worth', allowed: false, reason: 'ai_off', message: 'Off' })
    await renderWithRouter(<ExplainPanel subject={{ kind: 'net_worth' }} what="my net worth" />)
    await waitFor(() => expect(access.fetchAccess).toHaveBeenCalled())
    await new Promise((r) => setTimeout(r, 0))
    expect(screen.queryByRole('button', { name: /Explain/ })).not.toBeInTheDocument()
    expect(screen.queryByText('Off')).not.toBeInTheDocument()
  })

  it('explains on request and spells out signs in words', async () => {
    mockAiAccess({ key: 'explain.net_worth', price_inr: '1.00' })
    vi.mocked(svc.explain).mockResolvedValue(result)
    await renderWithRouter(<ExplainPanel subject={{ kind: 'net_worth' }} what="my net worth" />)

    expect(await screen.findByText(/per explanation from your wallet/)).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Explain my net worth' }))

    expect(vi.mocked(svc.explain).mock.calls[0]?.[0]).toEqual({ kind: 'net_worth' })
    expect(await screen.findByRole('heading', { name: 'Your net worth' })).toBeInTheDocument()
    expect(screen.getByText('Down ₹20,000')).toBeInTheDocument()
    expect(screen.getByText('Minus 3.5%')).toBeInTheDocument()
    expect(screen.getByText('₹39,50,000')).toBeInTheDocument()
    expect(screen.getByText(/^1 Sept? 2026$/)).toBeInTheDocument()
    expect(screen.getByText(/aren’t among the figures above/)).toBeInTheDocument()
    expect(screen.queryByText(/at no charge/)).not.toBeInTheDocument()
  })

  it('says when the explanation was reused for free', async () => {
    mockAiAccess({ key: 'explain.goal' })
    vi.mocked(svc.explain).mockResolvedValue({ ...result, cached: true, unverified: [] })
    await renderWithRouter(<ExplainPanel subject={{ kind: 'goal', id: 'g1' }} what="this goal" />)
    await userEvent.click(await screen.findByRole('button', { name: 'Explain this goal' }))
    expect(await screen.findByText(/at no charge/)).toBeInTheDocument()
  })
})
