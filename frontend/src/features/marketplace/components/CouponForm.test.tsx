import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'

import { renderWithRouter } from '@/test/render'

import { createCoupon, updateCoupon } from '../services/marketplace.api'
import type { Coupon } from '../types'
import { CouponForm } from './CouponForm'

vi.mock('../services/marketplace.api', async (importOriginal) => ({
  ...(await importOriginal<object>()),
  createCoupon: vi.fn(),
  updateCoupon: vi.fn(),
}))

const coupon: Coupon = {
  id: 'c1',
  code: 'WELCOME10',
  description: 'First order',
  percent_off: 10,
  max_discount: '200.00',
  max_uses: null,
  uses: 3,
  expires_on: '2027-03-31',
  allowed_emails: null,
  is_active: true,
  created_at: '2026-01-01T00:00:00Z',
}

describe('CouponForm', () => {
  beforeEach(() => vi.clearAllMocks())

  it('creates a coupon with an email list and nulls for blanks', async () => {
    vi.mocked(createCoupon).mockResolvedValue(coupon)
    const onDone = vi.fn()
    const user = userEvent.setup()
    await renderWithRouter(<CouponForm tenant="t1" onDone={onDone} />)
    await user.type(screen.getByLabelText('Code'), 'diwali-25')
    await user.type(screen.getByLabelText('Discount (%)'), '25')
    await user.clear(screen.getByLabelText('Valid until'))
    await user.type(screen.getByLabelText('Valid until'), '2026-11-30')
    await user.type(
      screen.getByLabelText('Only for these emails (optional)'),
      'Asha@Example.com\nravi@example.com, ',
    )
    await user.click(screen.getByRole('button', { name: 'Add coupon' }))
    await waitFor(() => expect(onDone).toHaveBeenCalled())
    expect(vi.mocked(createCoupon).mock.calls[0]![0]).toMatchObject({
      tenant: 't1',
      body: {
        code: 'diwali-25',
        description: null,
        percent_off: 25,
        max_discount: null,
        max_uses: null,
        expires_on: '2026-11-30',
        allowed_emails: ['asha@example.com', 'ravi@example.com'],
        is_active: true,
      },
    })
  })

  it('rejects a bad email and a discount over 100 without calling the API', async () => {
    const user = userEvent.setup()
    await renderWithRouter(<CouponForm onDone={() => {}} />)
    await user.type(screen.getByLabelText('Code'), 'BIG')
    await user.type(screen.getByLabelText('Discount (%)'), '150')
    await user.type(screen.getByLabelText('Only for these emails (optional)'), 'not-an-email')
    await user.click(screen.getByRole('button', { name: 'Add coupon' }))
    expect(await screen.findByText('Enter a whole number from 1 to 100')).toBeInTheDocument()
    expect(screen.getByText('One of these isn’t an email address')).toBeInTheDocument()
    expect(createCoupon).not.toHaveBeenCalled()
  })

  it('never sends the code on edit, and clears a removed cap', async () => {
    vi.mocked(updateCoupon).mockResolvedValue(coupon)
    const onDone = vi.fn()
    const user = userEvent.setup()
    await renderWithRouter(<CouponForm coupon={coupon} onDone={onDone} />)
    expect(screen.getByLabelText('Code')).toHaveAttribute('readonly')
    await user.clear(screen.getByLabelText('Largest discount (₹, optional)'))
    await user.click(screen.getByRole('button', { name: 'Save changes' }))
    await waitFor(() => expect(onDone).toHaveBeenCalled())
    const { id, body } = vi.mocked(updateCoupon).mock.calls[0]![0]
    expect(id).toBe('c1')
    expect(body).not.toHaveProperty('code')
    expect(body).toMatchObject({ max_discount: null, percent_off: 10 })
  })
})
