import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'

import { ApiError } from '@/lib/api/client'
import { renderWithRouter } from '@/test/render'

import { fetchMe, login } from '../services/auth.api'
import { LoginForm } from './LoginForm'

vi.mock('../services/auth.api', () => ({ login: vi.fn(), fetchMe: vi.fn() }))

async function fill(email: string, password: string) {
  const user = userEvent.setup()
  if (email) await user.type(screen.getByLabelText('Email'), email)
  if (password) await user.type(screen.getByLabelText('Password'), password)
  await user.click(screen.getByRole('button', { name: 'Sign in' }))
}

describe('LoginForm', () => {
  beforeEach(() => vi.clearAllMocks())

  it('validates before calling the API', async () => {
    await renderWithRouter(<LoginForm />)
    await fill('not-an-email', '')
    expect(await screen.findByText('Enter a valid email address')).toBeInTheDocument()
    expect(screen.getByText('Enter your password')).toBeInTheDocument()
    expect(login).not.toHaveBeenCalled()
  })

  it('shows one generic message for bad credentials', async () => {
    vi.mocked(login).mockRejectedValue(
      new ApiError(401, { error: { code: 'invalid_credentials', message: 'x' } }),
    )
    await renderWithRouter(<LoginForm />)
    await fill('a@b.co', 'wrong-password')
    expect(await screen.findByRole('alert')).toHaveTextContent(
      'That email and password don’t match an account.',
    )
  })

  it('signs in and goes to a safe redirect only', async () => {
    vi.mocked(login).mockResolvedValue(undefined as never)
    vi.mocked(fetchMe).mockResolvedValue({ email: 'a@b.co' } as never)
    const { router, queryClient } = await renderWithRouter(
      <LoginForm redirect="https://evil.example" />,
    )
    await fill('a@b.co', 'correct-horse-battery')
    await waitFor(() => expect(router.state.location.pathname).toBe('/dashboard'))
    expect(login).toHaveBeenCalledWith('a@b.co', 'correct-horse-battery')
    expect(queryClient.getQueryData(['session'])).toEqual({ email: 'a@b.co' })
  })
})
