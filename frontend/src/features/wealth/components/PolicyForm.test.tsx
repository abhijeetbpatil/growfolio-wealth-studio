import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'

import { ApiError } from '@/lib/api/client'
import { renderWithRouter } from '@/test/render'

import { createItem, createPolicy } from '../services/wealth.api'
import { ItemForm } from './ItemForm'
import { PolicyForm } from './PolicyForm'

vi.mock('../services/wealth.api', async (importOriginal) => ({
  ...(await importOriginal<object>()),
  createItem: vi.fn(),
  createPolicy: vi.fn(),
}))

describe('PolicyForm', () => {
  beforeEach(() => vi.clearAllMocks())

  it('rejects an end date before the start date without calling the API', async () => {
    const user = userEvent.setup()
    await renderWithRouter(<PolicyForm onDone={() => {}} />)
    await user.type(screen.getByLabelText('Insurer'), 'Star Health')
    await user.type(screen.getByLabelText('Sum insured (₹)'), '10,00,000')
    await user.type(screen.getByLabelText('Yearly premium (₹)'), '18000')
    await user.type(screen.getByLabelText('Starts'), '2026-04-01')
    await user.type(screen.getByLabelText('Ends or renews (optional)'), '2026-03-01')
    await user.click(screen.getByRole('button', { name: 'Add policy' }))
    expect(await screen.findByText('End date must be after the start date')).toBeInTheDocument()
    expect(createPolicy).not.toHaveBeenCalled()
  })

  it('sends plain decimals and nulls for blanks', async () => {
    vi.mocked(createPolicy).mockResolvedValue({} as never)
    const onDone = vi.fn()
    const user = userEvent.setup()
    await renderWithRouter(<PolicyForm onDone={onDone} />)
    await user.type(screen.getByLabelText('Insurer'), 'Star Health')
    await user.type(screen.getByLabelText('Sum insured (₹)'), '10,00,000')
    await user.type(screen.getByLabelText('Yearly premium (₹)'), '18,000.50')
    await user.type(screen.getByLabelText('Starts'), '2026-04-01')
    await user.type(screen.getByLabelText('People covered (optional)'), '3')
    await user.click(screen.getByRole('button', { name: 'Add policy' }))
    await waitFor(() => expect(onDone).toHaveBeenCalled())
    expect(vi.mocked(createPolicy).mock.calls[0]![0]).toEqual({
      policy_type: 'health',
      insurer: 'Star Health',
      plan_name: null,
      policy_number: null,
      sum_insured: '1000000',
      annual_premium: '18000.50',
      start_date: '2026-04-01',
      end_date: null,
      members_covered: 3,
      notes: null,
    })
  })
})

describe('ItemForm', () => {
  it('puts server field errors next to the field', async () => {
    vi.mocked(createItem).mockRejectedValue(
      new ApiError(422, {
        error: {
          code: 'validation_error',
          message: 'Check the highlighted fields',
          details: [{ loc: ['body', 'amount'], msg: 'Value error, Too large' }],
        },
      }),
    )
    const user = userEvent.setup()
    await renderWithRouter(<ItemForm kind="liability" onDone={() => {}} />)
    expect(screen.getByLabelText('Category')).toHaveValue('home_loan')
    await user.type(screen.getByLabelText('Name'), 'SBI home loan')
    await user.type(screen.getByLabelText('Amount outstanding (₹)'), '4500000')
    await user.click(screen.getByRole('button', { name: 'Add debt' }))
    expect(await screen.findByText('Too large')).toBeInTheDocument()
    expect(screen.getByLabelText('Amount outstanding (₹)')).toHaveAttribute('aria-invalid', 'true')
  })
})
