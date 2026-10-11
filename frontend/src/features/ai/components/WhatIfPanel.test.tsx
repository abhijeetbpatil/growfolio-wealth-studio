import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'

import * as access from '@/features/ai/services/access.api'
import { mockAiAccess } from '@/test/ai'
import { renderWithRouter } from '@/test/render'

import * as svc from '../services/assist.api'
import type { WhatIfOut } from '../types'
import { WhatIfPanel } from './WhatIfPanel'

vi.mock('@/features/ai/services/access.api')
vi.mock('../services/assist.api')
vi.mock('../services/copilot.api')

const out: WhatIfOut = {
  feature: 'whatif.goal',
  title: 'Retire at 55',
  baseline: [
    { label: 'Shortfall', value: '1200000.00', kind: 'inr', change: null },
    { label: 'Target date', value: '2041-06-01', kind: 'date', change: null },
  ],
  variants: [
    {
      label: 'Retire at 57',
      changes: [
        {
          field: 'target_age',
          label: 'Your age at the target date',
          before: '55',
          after: '57',
          kind: 'years',
        },
      ],
      figures: [
        { label: 'Shortfall', value: '400000.00', kind: 'inr', change: '-800000.00' },
        { label: 'Target date', value: '2043-06-01', kind: 'date', change: null },
      ],
      proposal: {
        id: 'p1',
        kind: 'goal.update',
        title: 'Move the target date',
        status: 'pending',
        changes: [
          { field: 'target_date', label: 'Target date', before: '2041-06-01', after: '2043-06-01' },
        ],
        link: '/goals',
        result_id: null,
        created_at: '2026-10-11T10:00:00Z',
        expires_at: new Date(Date.now() + 86_400_000).toISOString(),
      },
    },
  ],
  dropped: ["Monthly contribution: 40000 isn't in your question"],
  clarify: null,
  usage_id: 'u1',
  charged_inr: '2.00',
  disclaimer: 'Not investment advice.',
}

describe('WhatIfPanel', () => {
  it('is not there when AI is off', async () => {
    mockAiAccess({ key: 'whatif.goal', allowed: false, reason: 'ai_off', message: 'Off' })
    await renderWithRouter(<WhatIfPanel subject={{ kind: 'goal', id: 'g1' }} example="e.g." />)
    await waitFor(() => expect(access.fetchAccess).toHaveBeenCalled())
    await new Promise((r) => setTimeout(r, 0))
    expect(screen.queryByRole('button', { name: /what-if/ })).not.toBeInTheDocument()
  })

  it('compares the scenario with today and suggests the change', async () => {
    mockAiAccess({ key: 'whatif.goal', price_inr: '2.00' })
    vi.mocked(svc.whatIf).mockResolvedValue(out)
    await renderWithRouter(
      <WhatIfPanel subject={{ kind: 'goal', id: 'g1' }} example="e.g. What if I retire at 57?" />,
    )

    await userEvent.click(await screen.findByRole('button', { name: 'Try a what-if' }))
    expect(screen.getByText(/per comparison from your wallet/)).toBeInTheDocument()
    await userEvent.type(
      screen.getByRole('textbox', { name: 'What would you change?' }),
      'Retire at 57?',
    )
    await userEvent.click(screen.getByRole('button', { name: 'Compare' }))

    expect(vi.mocked(svc.whatIf).mock.calls[0]?.[0]).toEqual({
      subject: { kind: 'goal', id: 'g1' },
      question: 'Retire at 57?',
    })
    const table = await screen.findByRole('table', { name: /today and each scenario/ })
    const shortfall = within(table).getByRole('row', { name: /Shortfall/ })
    expect(within(shortfall).getByText('₹12,00,000')).toBeInTheDocument()
    expect(within(shortfall).getByText('Down ₹8,00,000')).toBeInTheDocument()
    expect(within(table).getByRole('columnheader', { name: 'Retire at 57' })).toBeInTheDocument()
    expect(screen.getByText(/Your age at the target date 55 years → 57 years/)).toBeInTheDocument()
    expect(screen.getByText('Move the target date')).toBeInTheDocument()
    expect(
      screen.getByText("Monthly contribution: 40000 isn't in your question"),
    ).toBeInTheDocument()
  })
})
