import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'

import { routeCalculator } from '@/features/ai/services/assist.api'
import { mockAiAccess } from '@/test/ai'
import { renderWithRouter } from '@/test/render'

import { CalculatorFinder } from './CalculatorFinder'

vi.mock('@/features/ai/services/access.api')
vi.mock('@/features/ai/services/assist.api')

const LABEL = 'Your question'

describe('CalculatorFinder', () => {
  it('opens the chosen calculator with the stated values in history state, not the URL', async () => {
    mockAiAccess({ key: 'calculators.route', audience: 'user', price_inr: '1' })
    vi.mocked(routeCalculator).mockResolvedValue({
      calculator: { key: 'emi', name: 'EMI calculator' },
      reason: 'Works out the monthly payment.',
      inputs: { loan_amount: '6400000' },
      dropped: ['annual_rate_pct: 8.5 (not in your question)'],
      alternatives: [{ key: 'rent-vs-buy', name: 'Rent vs buy' }],
      clarify: null,
      usage_id: 'u1',
      charged_inr: '1.00',
    })
    const user = userEvent.setup()
    const { router } = await renderWithRouter(<CalculatorFinder />)

    await user.type(await screen.findByLabelText(LABEL), 'EMI on a ₹64L loan?')
    await user.click(screen.getByRole('button', { name: 'Find' }))

    expect(await screen.findByText('EMI calculator')).toBeInTheDocument()
    expect(screen.getByText(/One value from your question filled in/)).toBeInTheDocument()
    expect(screen.getByText('annual_rate_pct: 8.5 (not in your question)')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Rent vs buy' })).toHaveAttribute(
      'href',
      '/calculators/rent-vs-buy',
    )

    await user.click(screen.getByRole('button', { name: 'Open calculator' }))
    await waitFor(() => expect(router.state.location.pathname).toBe('/calculators/emi'))
    expect(router.state.location.search).toEqual({})
    expect(router.state.location.state.prefill).toEqual({ loan_amount: '6400000' })
  })

  it('asks a clarifying question when nothing fits', async () => {
    mockAiAccess({ key: 'calculators.route', audience: 'user' })
    vi.mocked(routeCalculator).mockResolvedValue({
      calculator: null,
      reason: '',
      inputs: {},
      dropped: [],
      alternatives: [],
      clarify: 'Is this about a loan or an investment?',
      usage_id: 'u2',
      charged_inr: '1.00',
    })
    const user = userEvent.setup()
    await renderWithRouter(<CalculatorFinder />)
    await user.type(await screen.findByLabelText(LABEL), 'Money?')
    await user.click(screen.getByRole('button', { name: 'Find' }))

    expect(await screen.findByText('Is this about a loan or an investment?')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Open calculator' })).not.toBeInTheDocument()
  })
})
