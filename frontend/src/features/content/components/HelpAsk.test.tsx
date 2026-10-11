import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'

import { askHelp } from '@/features/ai/services/assist.api'
import { mockAiAccess } from '@/test/ai'
import { renderWithRouter } from '@/test/render'

import { HelpAsk } from './HelpAsk'

vi.mock('@/features/ai/services/access.api')
vi.mock('@/features/ai/services/assist.api')

const ask = async (question: string) => {
  const user = userEvent.setup()
  await user.type(await screen.findByLabelText('Your question'), question)
  await user.click(screen.getByRole('button', { name: 'Ask' }))
}

describe('HelpAsk', () => {
  it('answers with links to its sources and flags figures they lack', async () => {
    mockAiAccess({ key: 'help.answer', audience: 'user' })
    vi.mocked(askHelp).mockResolvedValue({
      answered: true,
      answer: 'Open Wallet and choose Add money, up to ₹75,000.',
      sources: [
        { kind: 'faq', id: 'f1', title: 'How do I add money?', slug: null, snippet: '' },
        { kind: 'post', id: 'p1', title: 'Wallet basics', slug: 'wallet-basics', snippet: '' },
      ],
      unverified: ['75,000'],
      usage_id: 'u1',
      charged_inr: '0',
      disclaimer: 'General information only.',
    })
    await renderWithRouter(<HelpAsk />)
    await ask('How do I add money?')

    expect(await screen.findByText(/up to ₹75,000/)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Wallet basics' })).toHaveAttribute(
      'href',
      '/blog/wallet-basics',
    )
    expect(screen.getByText('How do I add money?')).toBeInTheDocument()
    expect(screen.getByText(/aren’t in the pages it links to/)).toBeInTheDocument()
    expect(askHelp).toHaveBeenCalledWith({ question: 'How do I add money?' })
  })

  it('says the question was passed on when the pages don’t cover it', async () => {
    mockAiAccess({ key: 'help.answer', audience: 'user' })
    vi.mocked(askHelp).mockResolvedValue({
      answered: false,
      answer: null,
      sources: [],
      unverified: [],
      usage_id: null,
      charged_inr: '0',
      disclaimer: '',
    })
    await renderWithRouter(<HelpAsk />)
    await ask('Can I pay rent here?')

    expect(await screen.findByText('The help pages don’t cover that yet.')).toBeInTheDocument()
    expect(screen.getByText(/without your name/)).toBeInTheDocument()
  })

  it('is hidden when AI is off', async () => {
    mockAiAccess({ key: 'help.answer', allowed: false, reason: 'ai_off' })
    const { container } = await renderWithRouter(<HelpAsk />)
    await new Promise((r) => setTimeout(r, 0))
    expect(container).toBeEmptyDOMElement()
  })
})
