import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'

import * as access from '@/features/ai/services/access.api'
import { draftPick } from '@/features/ai/services/assist.api'
import { renderWithRouter } from '@/test/render'

import type { Shelf } from '../types'
import { PickForm } from './PickForm'

vi.mock('@/features/ai/services/access.api')
vi.mock('@/features/ai/services/assist.api')

const shelves: Shelf[] = [
  { id: 's1', kind: 'sip', name: 'SIP picks', description: null, is_active: true },
]

describe('PickForm AI write-up', () => {
  it('writes up the notes for the chosen shelf and flags figures the notes lack', async () => {
    vi.mocked(access.fetchAccess).mockResolvedValue({
      balance_inr: '0',
      disclaimer: '',
      features: [
        {
          key: 'admin.pick.draft',
          label: 'Smart Pick write-up',
          audience: 'admin',
          allowed: true,
          reason: null,
          message: null,
          price_inr: '0',
        },
      ],
    })
    vi.mocked(access.postEvent).mockResolvedValue(undefined)
    vi.mocked(draftPick).mockResolvedValue({
      usage_id: 'u1',
      charged_inr: '0',
      draft: {
        title: 'A low-cost core holding',
        summary: 'A broad index fund for long-term savers.',
        thesis: 'Costs are low.',
        risks: ['Markets can fall 30% or more'],
        exit_plan: 'Review yearly.',
        horizon: '5+ years',
        claims_to_verify: [],
      },
      findings: [],
      unverified: ['18'],
    })
    const user = userEvent.setup()
    await renderWithRouter(<PickForm shelves={shelves} onDone={() => {}} />)

    await user.click(await screen.findByRole('button', { name: 'Write up with AI' }))
    await user.type(screen.getAllByLabelText('Instrument')[0]!, 'Nifty 50 index fund')
    await user.type(
      screen.getByLabelText('Your research notes'),
      'Expense ratio 0.2%, tracks the index closely.',
    )
    await user.click(screen.getByRole('button', { name: 'Write it up' }))

    expect(await screen.findByText(/aren’t in your research notes/)).toBeInTheDocument()
    expect(screen.getByText('“18”')).toBeInTheDocument()
    expect(draftPick).toHaveBeenCalledWith({
      kind: 'sip',
      instrument: 'Nifty 50 index fund',
      notes: 'Expense ratio 0.2%, tracks the index closely.',
    })
    expect(screen.getByLabelText('Title')).toHaveValue('A low-cost core holding')
    expect(screen.getByLabelText('Hold for')).toHaveValue('5+ years')
    expect(screen.getByLabelText('Research notes')).toHaveValue(
      'Why now\nCosts are low.\n\nRisks\n• Markets can fall 30% or more\n\nWhen to exit\nReview yearly.',
    )
  })
})
