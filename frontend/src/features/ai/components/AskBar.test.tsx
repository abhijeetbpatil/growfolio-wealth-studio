import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'

import { mockAiAccess } from '@/test/ai'
import { renderWithRouter } from '@/test/render'

import { usePageSubject } from '../hooks/usePageSubject'
import * as svc from '../services/copilot.api'
import type { AskOut } from '../types'
import { AskBar, AskBarProvider } from './AskBar'

vi.mock('@/features/ai/services/access.api')
vi.mock('../services/copilot.api')

function GoalsPage() {
  usePageSubject({ kind: 'net_worth' }, 'your net worth')
  return null
}

const message = { created_at: '2026-10-11T10:00:00Z', follow_ups: [], tools: [], unverified: [] }
const answer: AskOut = {
  conversation: { id: 'c1', title: 'Why did it fall?', updated_at: '2026-10-11T10:00:00Z' },
  question: {
    ...message,
    id: 'm1',
    role: 'user',
    content: 'Why did it fall?',
    context: { kind: 'net_worth', title: 'Net worth' },
    proposals: [],
  },
  answer: {
    ...message,
    id: 'm2',
    role: 'assistant',
    content: 'Your home loan grew.',
    proposals: [
      {
        id: 'p1',
        kind: 'net_worth_item.update',
        title: 'Update the home loan',
        status: 'pending',
        changes: [{ field: 'amount', label: 'Amount', before: '5200000.00', after: '5100000.00' }],
        link: '/net-worth',
        result_id: null,
        created_at: '2026-10-11T10:00:01Z',
        expires_at: new Date(Date.now() + 86_400_000).toISOString(),
      },
    ],
  },
  disclaimer: 'Not investment advice.',
  charged_inr: '3.00',
}

describe('AskBar', () => {
  it('opens with Ctrl+K and asks about the page being shown', async () => {
    mockAiAccess({ key: 'copilot.chat', audience: 'user' })
    vi.mocked(svc.ask).mockResolvedValue(answer)
    await renderWithRouter(
      <AskBarProvider>
        <GoalsPage />
        <AskBar />
      </AskBarProvider>,
    )
    await screen.findByRole('button', { name: /Ask/ })

    await userEvent.keyboard('{Control>}k{/Control}')
    expect(await screen.findByText(/Asking about your net worth/)).toBeInTheDocument()

    await userEvent.type(screen.getByLabelText('Your question'), 'Why did it fall?{Enter}')
    expect(vi.mocked(svc.ask).mock.calls[0]?.[0]).toEqual({
      message: 'Why did it fall?',
      conversation_id: undefined,
      context: { kind: 'net_worth' },
    })
    expect(await screen.findByText('Your home loan grew.')).toBeInTheDocument()
    expect(screen.getByText('Asked from Net worth')).toBeInTheDocument()
    expect(
      screen.getByRole('article', { name: 'Suggestion: Update the home loan' }),
    ).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Continue in Ask Growfolio' })).toHaveAttribute(
      'href',
      '/copilot?c=c1',
    )
  })

  it('is not there when AI is off', async () => {
    mockAiAccess({ key: 'copilot.chat', allowed: false, reason: 'ai_off', message: 'Off' })
    await renderWithRouter(
      <AskBarProvider>
        <AskBar />
      </AskBarProvider>,
    )
    await new Promise((r) => setTimeout(r, 0))
    expect(screen.queryByRole('button', { name: /Ask/ })).not.toBeInTheDocument()
  })
})
