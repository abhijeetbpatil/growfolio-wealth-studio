import { render, screen, within } from '@testing-library/react'

import type { RegimeResult, TaxReport } from '../types'
import { Breakdown } from './Breakdown'
import { RegimeChoice } from './RegimeChoice'
import { AdvanceTaxSchedule } from './Suggestions'

const regime = (r: 'new' | 'old', over: Partial<RegimeResult> = {}): RegimeResult => ({
  regime: r,
  gross_income: '1500000',
  income: [{ key: 'salary', label: 'Salary', amount: '1425000' }],
  gross_total_income: '1425000',
  deductions: [],
  total_deductions: '0',
  total_income: '1425000',
  tax: [{ key: 'slab', label: 'Tax at slab rates', amount: '93750' }],
  total_tax: '97500',
  effective_rate_pct: '6.50',
  marginal_rate_pct: '15.60',
  hra: null,
  notes: [],
  ...over,
})

const report: TaxReport = {
  financial_year: '2026-27',
  regime: 'new',
  new: regime('new'),
  old: regime('old', {
    total_tax: '257400',
    tax: [
      { key: 'slab', label: 'Tax at slab rates', amount: '247500' },
      { key: 'rebate', label: 'Rebate under 87A', amount: '-12500' },
    ],
  }),
  better: 'new',
  difference: '159900',
  break_even_deductions: '544000',
  recommendations: [],
  advance_tax: {
    required: true,
    reason: 'required',
    liability: '208000',
    paid: '31200',
    balance: '176800',
    instalments: [
      { due: '2026-06-15', cumulative_pct: '15', cumulative_amount: '31200', status: 'paid' },
      { due: '2026-09-15', cumulative_pct: '45', cumulative_amount: '93600', status: 'short' },
      { due: '2026-12-15', cumulative_pct: '75', cumulative_amount: '156000', status: 'next' },
      { due: '2027-03-15', cumulative_pct: '100', cumulative_amount: '208000', status: 'upcoming' },
    ],
  },
}

const radio = {
  name: 'regime' as const,
  onChange: async () => {},
  onBlur: async () => {},
  ref: () => {},
}

describe('tax report', () => {
  it('marks the cheaper regime in words, not just colour, and gives the break-even', () => {
    render(<RegimeChoice report={report} radio={radio} />)
    const newCard = screen.getByLabelText(/New regime/).closest('label')!
    expect(within(newCard).getByText(/Lower by/)).toHaveTextContent('Lower by ₹1,59,900')
    const oldCard = screen.getByLabelText(/Old regime/).closest('label')!
    expect(oldCard).toHaveTextContent('₹1,59,900 more')
    expect(screen.getByText(/more in deductions/)).toHaveTextContent('₹5,44,000')
  })

  it('lines both regimes up, with reductions shown as negatives', () => {
    render(<Breakdown report={report} />)
    const rebate = screen.getByRole('row', { name: /Rebate under 87A/ })
    expect(rebate).toHaveTextContent('—') // no rebate line in the new regime
    expect(rebate).toHaveTextContent('−₹12,500')
    expect(screen.getByRole('row', { name: /Tax for the year/ })).toHaveTextContent(
      '₹97,500₹2,57,400',
    )
  })

  it('labels each instalment status in text', () => {
    render(<AdvanceTaxSchedule advance={report.advance_tax} />)
    const items = screen.getAllByRole('listitem')
    expect(items.map((li) => li.textContent?.match(/(Paid|Behind|Next|Later)$/)?.[1])).toEqual([
      'Paid',
      'Behind',
      'Next',
      'Later',
    ])
    expect(screen.getByText(/still to pay/)).toHaveTextContent('₹1,76,800')
  })

  it('explains when no advance tax is due', () => {
    render(
      <AdvanceTaxSchedule
        advance={{
          ...report.advance_tax,
          required: false,
          reason: 'senior_exempt',
          instalments: [],
        }}
      />,
    )
    expect(screen.getByText(/aged 60 or over/)).toBeInTheDocument()
  })
})
