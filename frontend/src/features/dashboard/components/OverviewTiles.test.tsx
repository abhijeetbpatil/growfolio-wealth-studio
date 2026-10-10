import { screen } from '@testing-library/react'

import { renderWithRouter } from '@/test/render'

import type { Dashboard } from '../types'
import { OverviewTiles } from './OverviewTiles'

const empty: Dashboard = {
  first_name: 'Asha',
  profile_completion_pct: 20,
  net_worth: { assets: '0', liabilities: '0', net_worth: '0', change: null, change_since: null },
  cash_flow: {
    monthly_income: null,
    monthly_expenses: null,
    monthly_surplus: null,
    savings_rate_pct: null,
    liquid_savings: '0',
    emergency_months: null,
  },
  portfolio: {
    holdings: 0,
    invested: '0',
    current_value: '0',
    gain: '0',
    gain_pct: null,
    xirr_pct: null,
  },
  goals: { total: 0, on_track: 0, top: [] },
  insurance: {
    policies: 0,
    annual_premium: '0',
    renewals_due: 0,
    cover: [
      { policy_type: 'life', status: 'no_target', gap: null },
      { policy_type: 'health', status: 'none', gap: null },
    ],
  },
  tax: {
    financial_year: '2026-27',
    label: 'FY 2026-27',
    saved: false,
    regime: 'new',
    total_tax: '0',
    better: null,
    best_saving: '0',
  },
}

describe('OverviewTiles', () => {
  it('turns missing data into a next step instead of zeros', async () => {
    await renderWithRouter(<OverviewTiles data={empty} />)
    expect(screen.getByText(/Add your income and expenses/)).toBeInTheDocument()
    expect(screen.getByText(/Add what you’ve invested in/)).toBeInTheDocument()
    expect(screen.getByText(/Set a goal/)).toBeInTheDocument()
    expect(screen.getByText('No cover')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /^Goals/ })).toHaveAttribute('href', '/goals')
  })

  it('shows a shortfall with a minus sign, not only red', async () => {
    await renderWithRouter(
      <OverviewTiles
        data={{
          ...empty,
          cash_flow: {
            ...empty.cash_flow,
            monthly_income: '50000',
            monthly_expenses: '60000',
            monthly_surplus: '-10000.00',
            savings_rate_pct: '-20',
          },
        }}
      />,
    )
    expect(screen.getByText('−₹10,000')).toHaveClass('text-loss')
    expect(screen.getByText(/More going out than coming in/)).toBeInTheDocument()
  })
})
