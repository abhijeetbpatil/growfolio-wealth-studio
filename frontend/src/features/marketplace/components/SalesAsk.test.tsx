import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'

import { askSales } from '@/features/ai/services/assist.api'
import { mockAiAccess } from '@/test/ai'
import { renderWithRouter } from '@/test/render'

import { SalesAsk } from './SalesAsk'

vi.mock('@/features/ai/services/access.api')
vi.mock('@/features/ai/services/assist.api')

describe('SalesAsk', () => {
  it('answers, flags figures the data lacks, and asks a follow-up in one tap', async () => {
    mockAiAccess({ key: 'admin.sales.ask' })
    vi.mocked(askSales).mockResolvedValue({
      usage_id: 'u1',
      charged_inr: '0',
      answer: 'Revenue was ₹360.00 from 4 orders.',
      follow_ups: ['Which pick sold most?'],
      unverified: ['45'],
    })
    const user = userEvent.setup()
    await renderWithRouter(<SalesAsk />)

    await user.type(await screen.findByRole('textbox'), 'How did September go?')
    await user.click(screen.getByRole('button', { name: 'Ask' }))

    expect(await screen.findByText('Revenue was ₹360.00 from 4 orders.')).toBeInTheDocument()
    expect(screen.getByText(/aren’t in the sales figures it looked at/)).toBeInTheDocument()
    expect(screen.getByText('“45”')).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Which pick sold most?' }))
    expect(askSales).toHaveBeenLastCalledWith({ question: 'Which pick sold most?' })
  })

  it('shows nothing to staff without the AI permission', async () => {
    mockAiAccess()
    const { container } = await renderWithRouter(<SalesAsk />)
    await new Promise((r) => setTimeout(r, 0))
    expect(container).toBeEmptyDOMElement()
  })
})
