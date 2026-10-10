import { render, screen, within } from '@testing-library/react'

import type { CalcResult } from '../types'
import { ResultView } from './ResultView'

const RESULT: CalcResult = {
  metrics: [
    { key: 'invested', label: 'Total invested', value: '2400000', kind: 'inr', emphasis: false },
    { key: 'cagr', label: 'Return', value: '12', kind: 'pct', emphasis: false },
    { key: 'value', label: 'Maturity value', value: '9991479.19', kind: 'inr', emphasis: true },
  ],
  tables: [
    {
      key: 'compare',
      title: 'Strategies compared',
      chart: 'none',
      columns: [
        { key: 'strategy', label: 'Strategy', kind: 'text' },
        { key: 'months', label: 'Months', kind: 'months' },
        { key: 'interest', label: 'Interest', kind: 'inr' },
      ],
      rows: [{ strategy: 'Avalanche', months: '18', interest: '15230.4' }],
    },
  ],
  notes: ['Returns are not guaranteed.'],
}

describe('ResultView', () => {
  it('leads with the emphasised figure and lists the rest', () => {
    render(<ResultView result={RESULT} />)
    expect(screen.getByText('Maturity value').nextSibling).toHaveTextContent('₹99,91,479')
    expect(screen.getByText('Total invested').nextSibling).toHaveTextContent('₹24,00,000')
    expect(screen.getByText('Return').nextSibling).toHaveTextContent('12%')
    expect(screen.getByText('Returns are not guaranteed.')).toBeInTheDocument()
  })

  it('renders tables without charts as accessible tables', () => {
    render(<ResultView result={RESULT} />)
    const table = screen.getByRole('table', { name: 'Strategies compared' })
    const cells = within(table)
      .getAllByRole('cell')
      .map((c) => c.textContent)
    expect(cells).toEqual(['Avalanche', '18', '₹15,230.40'])
  })
})
