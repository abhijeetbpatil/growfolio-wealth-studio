import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'

import type { FieldErrors, FieldSpec, Inputs } from '../types'
import { CalculatorForm } from './CalculatorForm'

const FIELDS: FieldSpec[] = [
  { name: 'amount', label: 'Monthly investment', type: 'number', unit: 'inr' },
  { name: 'years', label: 'Period', type: 'integer', unit: 'years', help: 'Up to 60 years' },
  {
    name: 'mode',
    label: 'Mode',
    type: 'enum',
    options: [
      { value: 'sip', label: 'SIP' },
      { value: 'lumpsum', label: 'Lump sum' },
    ],
  },
  { name: 'eps_member', label: 'Member of EPS', type: 'boolean' },
  {
    name: 'debts',
    label: 'Debts',
    type: 'list',
    max_items: 2,
    item_fields: [
      { name: 'name', label: 'Name', type: 'text' },
      { name: 'balance', label: 'Balance', type: 'number', unit: 'inr' },
    ],
  },
]

const START: Inputs = {
  amount: '10000',
  years: 20,
  mode: 'sip',
  eps_member: true,
  debts: [{ name: 'Card', balance: '5000' }],
}

function Harness({ errors = {}, spy }: { errors?: FieldErrors; spy: (v: Inputs) => void }) {
  const [values, setValues] = useState(START)
  return (
    <CalculatorForm
      fields={FIELDS}
      values={values}
      errors={errors}
      onChange={(v) => {
        setValues(v)
        spy(v)
      }}
    />
  )
}

describe('CalculatorForm', () => {
  it('renders each field type from its spec and reports edits', async () => {
    const spy = vi.fn()
    const user = userEvent.setup()
    render(<Harness spy={spy} />)

    const amount = screen.getByLabelText('Monthly investment (₹)')
    expect(amount).toHaveValue('10000')
    expect(screen.getByLabelText('Period (years)')).toHaveAccessibleDescription('Up to 60 years')
    expect(screen.getByLabelText('Member of EPS')).toBeChecked()

    await user.clear(amount)
    await user.type(amount, '2500')
    await user.selectOptions(screen.getByLabelText('Mode'), 'Lump sum')
    await user.click(screen.getByLabelText('Member of EPS'))

    expect(spy).toHaveBeenLastCalledWith({
      ...START,
      amount: '2500',
      mode: 'lumpsum',
      eps_member: false,
    })
  })

  it('adds and removes list rows up to the limit', async () => {
    const spy = vi.fn()
    const user = userEvent.setup()
    render(<Harness spy={spy} />)

    await user.click(screen.getByRole('button', { name: 'Add a row' }))
    expect(spy).toHaveBeenLastCalledWith(
      expect.objectContaining({
        debts: [
          { name: 'Card', balance: '5000' },
          { name: '', balance: '' },
        ],
      }),
    )
    expect(screen.getByRole('button', { name: 'Add a row' })).toBeDisabled()

    await user.click(screen.getByRole('button', { name: 'Remove row 1' }))
    expect(spy).toHaveBeenLastCalledWith(
      expect.objectContaining({ debts: [{ name: '', balance: '' }] }),
    )
  })

  it('shows server errors against the field they belong to', () => {
    render(
      <Harness
        spy={vi.fn()}
        errors={{
          years: 'Input should be less than or equal to 60',
          'debts.0.balance': 'Field required',
          '': 'Retirement age must be after your current age',
        }}
      />,
    )
    expect(screen.getByLabelText('Period (years)')).toHaveAccessibleDescription(
      'Input should be less than or equal to 60',
    )
    expect(screen.getByLabelText('Balance (₹)')).toHaveAccessibleDescription('Field required')
    expect(screen.getByRole('alert')).toHaveTextContent('Retirement age must be after')
  })
})
