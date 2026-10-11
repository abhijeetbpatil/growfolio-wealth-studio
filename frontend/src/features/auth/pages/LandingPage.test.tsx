import { screen } from '@testing-library/react'

import { renderWithRouter } from '@/test/render'

import { LandingPage } from './LandingPage'

describe('LandingPage', () => {
  it('shows guests the AI features and how to unlock them, without letting them run', async () => {
    await renderWithRouter(<LandingPage />)
    expect(
      screen.getByRole('heading', { name: 'An assistant that reads your plan' }),
    ).toBeInTheDocument()
    expect(screen.getByText(/add money to\s+your Growfolio wallet/)).toBeInTheDocument()
    expect(screen.queryByRole('textbox')).not.toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Start your plan, free' })).toHaveAttribute(
      'href',
      '/register',
    )
  })
})
