import { render, screen, within } from '@testing-library/react'

import { Change } from './Figures'
import { ProportionBar } from './ProportionBar'

describe('Change', () => {
  it('spells out a loss with a sign and words, not just colour', () => {
    render(<Change value="-12500.00" pct="-4.2" />)
    const el = screen.getByText(/Loss of/).parentElement!
    expect(el).toHaveTextContent('Loss of−₹12,500 (−4.2%)')
    expect(el).toHaveClass('text-loss')
  })

  it('marks a gain', () => {
    render(<Change value="300" />)
    expect(screen.getByText(/Gain of/).parentElement).toHaveTextContent('Gain of+₹300')
  })
})

describe('ProportionBar', () => {
  it('groups everything past the top four once there are more than five', () => {
    const segments = [60, 50, 40, 30, 20, 10].map((value, i) => ({
      key: `k${i}`,
      label: `Type ${i}`,
      value,
    }))
    render(<ProportionBar label="Mix" segments={segments} />)
    const items = within(screen.getByRole('list')).getAllByRole('listitem')
    expect(items.map((li) => li.textContent)).toEqual([
      'Type 028.6%₹60',
      'Type 123.8%₹50',
      'Type 219%₹40',
      'Type 314.3%₹30',
      'Everything else14.3%₹30',
    ])
  })

  it('renders nothing when everything is zero', () => {
    const { container } = render(
      <ProportionBar label="Mix" segments={[{ key: 'a', label: 'A', value: 0 }]} />,
    )
    expect(container).toBeEmptyDOMElement()
  })
})
