import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'

import { ApiError } from '@/lib/api/client'
import { renderWithRouter } from '@/test/render'

import * as svc from '../services/copilot.api'
import type { Proposal } from '../types'
import { ProposalCard } from './ProposalCard'

vi.mock('../services/copilot.api')

const future = new Date(Date.now() + 86_400_000).toISOString()
const change: Proposal = {
  id: 'p1',
  kind: 'goal.update',
  title: 'Raise the retirement SIP',
  status: 'pending',
  changes: [
    {
      field: 'monthly_contribution',
      label: 'Monthly contribution',
      before: '20000.00',
      after: '25000.00',
    },
    { field: 'target_date', label: 'Target date', before: '2040-04-01', after: '2041-04-01' },
  ],
  link: '/goals',
  result_id: null,
  created_at: '2026-10-11T10:00:00Z',
  expires_at: future,
}

describe('ProposalCard', () => {
  it('shows what would change, and changes nothing until confirmed', async () => {
    vi.mocked(svc.confirmProposal).mockResolvedValue({
      ...change,
      status: 'accepted',
      result_id: 'g1',
    })
    await renderWithRouter(<ProposalCard proposal={change} />)

    const row = screen.getByRole('row', { name: /Monthly contribution/ })
    expect(within(row).getByText('₹20,000')).toBeInTheDocument()
    expect(within(row).getByText('₹25,000')).toBeInTheDocument()
    expect(screen.getByText('Waiting for you')).toBeInTheDocument()
    expect(svc.confirmProposal).not.toHaveBeenCalled()

    await userEvent.click(screen.getByRole('button', { name: 'Confirm' }))
    expect(vi.mocked(svc.confirmProposal).mock.calls[0]?.[0]).toBe('p1')
    expect(await screen.findByText('Done')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Open goals' })).toHaveAttribute('href', '/goals')
    expect(screen.queryByRole('button', { name: 'Confirm' })).not.toBeInTheDocument()
  })

  it('can be dismissed', async () => {
    vi.mocked(svc.rejectProposal).mockResolvedValue({ ...change, status: 'rejected' })
    await renderWithRouter(<ProposalCard proposal={change} />)
    await userEvent.click(screen.getByRole('button', { name: 'Dismiss' }))
    expect(await screen.findByText('Dismissed')).toBeInTheDocument()
  })

  it('shows why the server refused', async () => {
    vi.mocked(svc.confirmProposal).mockRejectedValue(
      new ApiError(409, {
        error: { code: 'conflict', message: 'This has changed since it was suggested.' },
      }),
    )
    await renderWithRouter(<ProposalCard proposal={change} />)
    await userEvent.click(screen.getByRole('button', { name: 'Confirm' }))
    expect(await screen.findByRole('alert')).toHaveTextContent(
      'This has changed since it was suggested.',
    )
  })

  it('offers nothing to confirm once expired', async () => {
    await renderWithRouter(
      <ProposalCard proposal={{ ...change, expires_at: '2026-01-01T00:00:00Z' }} />,
    )
    expect(screen.getByText(/has expired/)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Confirm' })).not.toBeInTheDocument()
  })

  it('lists the values of something new without a "now" column', async () => {
    await renderWithRouter(
      <ProposalCard
        proposal={{
          ...change,
          kind: 'goal.create',
          changes: [{ field: 'target_amount', label: 'Target amount', after: '500000.00' }],
        }}
      />,
    )
    expect(screen.queryByRole('columnheader', { name: 'Now' })).not.toBeInTheDocument()
    expect(screen.getByText('₹5,00,000')).toBeInTheDocument()
  })
})
