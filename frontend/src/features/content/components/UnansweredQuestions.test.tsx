import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'

import { suggestFaqs } from '@/features/ai/services/assist.api'
import { mockAiAccess } from '@/test/ai'
import { renderWithRouter } from '@/test/render'

import { clearHelpQuestions, helpQuestions } from '../services/content.api'
import { UnansweredQuestions } from './UnansweredQuestions'

vi.mock('@/features/ai/services/access.api')
vi.mock('@/features/ai/services/assist.api')
vi.mock('../services/content.api')

const QUESTIONS = [
  { id: 'q1', question: 'Tax report pdf?', created_at: '2026-10-01T09:00:00Z' },
  { id: 'q2', question: 'Download tax report', created_at: '2026-10-02T09:00:00Z' },
  { id: 'q3', question: 'Where is my nominee?', created_at: '2026-10-03T09:00:00Z' },
]
const SUGGESTION = {
  question: 'Can I download my tax report?',
  answer: 'Yes, from Tax planner.',
  category: 'Tax',
  examples: ['Tax report pdf?'],
  question_ids: ['q1', 'q2'],
  claims_to_verify: ['There is a PDF download.'],
  findings: [],
}

describe('UnansweredQuestions', () => {
  beforeEach(() => vi.clearAllMocks())

  it('suggests FAQs from the questions and hands one to the form', async () => {
    mockAiAccess({ key: 'admin.faq.suggest', price_inr: '5' })
    vi.mocked(helpQuestions).mockResolvedValue(QUESTIONS)
    vi.mocked(suggestFaqs).mockResolvedValue({
      suggestions: [SUGGESTION],
      usage_id: 'u1',
      charged_inr: '5.00',
    })
    const onUse = vi.fn()
    const user = userEvent.setup()
    await renderWithRouter(<UnansweredQuestions tenant="t1" onUse={onUse} />)

    expect(await screen.findByText('Where is my nominee?')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Suggest FAQs' }))
    expect(suggestFaqs).toHaveBeenCalledWith('t1')
    expect(await screen.findByText('Can I download my tax report?')).toBeInTheDocument()
    expect(screen.getByText(/There is a PDF download/)).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Use this' }))
    expect(onUse).toHaveBeenCalledWith(SUGGESTION)
  })

  it('clears a question, and drops a suggestion once its questions are gone', async () => {
    mockAiAccess({ key: 'admin.faq.suggest' })
    vi.mocked(helpQuestions).mockResolvedValue(QUESTIONS)
    vi.mocked(clearHelpQuestions).mockResolvedValue(undefined)
    vi.mocked(suggestFaqs).mockResolvedValue({
      suggestions: [SUGGESTION],
      usage_id: 'u1',
      charged_inr: '5.00',
    })
    const user = userEvent.setup()
    await renderWithRouter(<UnansweredQuestions onUse={vi.fn()} />)
    await user.click(await screen.findByRole('button', { name: 'Suggest FAQs' }))
    expect(await screen.findByText('Can I download my tax report?')).toBeInTheDocument()

    // Saving the FAQ resolves q1 and q2; the refetched list no longer has them.
    vi.mocked(helpQuestions).mockResolvedValue([QUESTIONS[2]!])
    await user.click(screen.getByRole('button', { name: 'Clear “Tax report pdf?”' }))
    expect(clearHelpQuestions).toHaveBeenCalledWith({ tenant: undefined, ids: ['q1'] })
    expect(await screen.findByText('No suggestions left to review.')).toBeInTheDocument()
  })

  it('says when nothing is waiting, without offering suggestions', async () => {
    mockAiAccess({ key: 'admin.faq.suggest' })
    vi.mocked(helpQuestions).mockResolvedValue([])
    await renderWithRouter(<UnansweredQuestions onUse={vi.fn()} />)
    expect(await screen.findByText(/Nothing waiting/)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Suggest FAQs' })).not.toBeInTheDocument()
  })
})
