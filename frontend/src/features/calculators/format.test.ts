import { ApiError } from '@/lib/api/client'

import { formatCell, formatValue } from './format'
import { fieldErrors } from './hooks/useCalculators'

describe('formatValue', () => {
  it.each([
    ['9991479.19', 'inr', '₹99,91,479'],
    ['437.5', 'inr', '₹437.50'],
    ['12.5', 'pct', '12.5%'],
    ['1', 'years', '1 year'],
    ['18', 'months', '18 months'],
    ['Avalanche', 'text', 'Avalanche'],
  ] as const)('%s as %s', (value, kind, out) => {
    expect(formatValue(value, kind)).toBe(out)
  })

  it('drops the unit word in table cells', () => {
    expect(formatCell('5', 'years')).toBe('5')
  })
})

describe('fieldErrors', () => {
  it('keys errors by their path below the body', () => {
    const err = new ApiError(422, {
      error: {
        code: 'validation_error',
        details: [
          { loc: ['body', 'years'], msg: 'Input should be greater than or equal to 1' },
          { loc: ['body', 'debts', 0, 'balance'], msg: 'Field required' },
          { loc: ['body'], msg: 'Value error, Retirement age must be after your current age' },
        ],
      },
    })
    expect(fieldErrors(err)).toEqual({
      years: 'Input should be greater than or equal to 1',
      'debts.0.balance': 'Field required',
      '': 'Retirement age must be after your current age',
    })
    expect(fieldErrors(new Error('offline'))).toEqual({})
  })
})
