import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'

import { ApiError } from '@/lib/api/client'
import { renderWithRouter } from '@/test/render'

import { postEntry } from '../services/wallet.api'
import type { Entry } from '../types'
import { EntryForm } from './EntryForm'

vi.mock('../services/wallet.api', async (importOriginal) => ({
  ...(await importOriginal<object>()),
  postEntry: vi.fn(),
}))

const entry = { balance_after: '1500' } as Entry
const keys = () => vi.mocked(postEntry).mock.calls.map(([v]) => v.key)

async function fill(amount: string) {
  const user = userEvent.setup()
  await user.clear(screen.getByLabelText('Amount (₹)'))
  await user.type(screen.getByLabelText('Amount (₹)'), amount)
  await user.clear(screen.getByLabelText('Reason'))
  await user.type(screen.getByLabelText('Reason'), 'Opening balance')
  await user.click(screen.getByRole('button', { name: 'Save entry' }))
}

describe('EntryForm', () => {
  beforeEach(() => vi.clearAllMocks())

  it('sends a plain decimal and the chosen kind', async () => {
    vi.mocked(postEntry).mockResolvedValue(entry)
    await renderWithRouter(<EntryForm userId="u1" name="Asha Rao" />)
    await fill('1,500')
    await waitFor(() => expect(postEntry).toHaveBeenCalledTimes(1))
    expect(vi.mocked(postEntry).mock.calls[0]![0]).toMatchObject({
      userId: 'u1',
      body: { kind: 'credit', amount: '1500', reason: 'Opening balance' },
    })
  })

  it('retries with the same key after a network failure, so money moves once', async () => {
    vi.mocked(postEntry).mockRejectedValueOnce(new TypeError('Failed to fetch'))
    vi.mocked(postEntry).mockResolvedValueOnce(entry)
    await renderWithRouter(<EntryForm userId="u1" name="Asha Rao" />)
    await fill('500')
    expect(await screen.findByText(/Could not reach Growfolio/)).toBeInTheDocument()
    await userEvent.setup().click(screen.getByRole('button', { name: 'Save entry' }))
    await waitFor(() => expect(postEntry).toHaveBeenCalledTimes(2))
    const [first, second] = keys()
    expect(first).toBe(second)
  })

  it('uses a fresh key once the server has answered', async () => {
    vi.mocked(postEntry).mockRejectedValueOnce(
      new ApiError(400, { error: { code: 'insufficient_funds', message: 'Not enough money' } }),
    )
    vi.mocked(postEntry).mockResolvedValueOnce(entry)
    vi.mocked(postEntry).mockResolvedValueOnce(entry)
    await renderWithRouter(<EntryForm userId="u1" name="Asha Rao" />)
    await fill('500')
    expect(await screen.findByText('Not enough money')).toBeInTheDocument()
    await fill('400')
    await waitFor(() => expect(postEntry).toHaveBeenCalledTimes(2))
    await fill('300')
    await waitFor(() => expect(postEntry).toHaveBeenCalledTimes(3))
    expect(new Set(keys()).size).toBe(3)
  })

  it('labels the amount as the new balance for a correction', async () => {
    await renderWithRouter(<EntryForm userId="u1" name="Asha Rao" />)
    await userEvent.setup().selectOptions(screen.getByLabelText('What to do'), 'adjustment')
    expect(screen.getByLabelText('New balance (₹)')).toBeInTheDocument()
    expect(screen.getByText(/Sets the balance to exactly this amount/)).toBeInTheDocument()
  })
})
