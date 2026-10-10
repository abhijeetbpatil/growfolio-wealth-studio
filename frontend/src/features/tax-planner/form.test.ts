import { MONEY_FIELDS, schema, toBody, toForm } from './form'
import type { TaxInputs } from './types'

const inputs = (over: Partial<TaxInputs> = {}) =>
  ({
    ...Object.fromEntries(MONEY_FIELDS.map((k) => [k, '0'])),
    age_group: 'under_60',
    resident: true,
    metro: false,
    presumptive_business: false,
    parents_senior: false,
    ...over,
  }) as TaxInputs

describe('tax form', () => {
  it('shows zeros as blanks and sends blanks back as zero', () => {
    const v = toForm('old', inputs({ salary: '1500000' }))
    expect(v.salary).toBe('1500000')
    expect(v.tds).toBe('')
    const parsed = schema.parse({ ...v, sec_80c: '1,50,000' })
    const body = toBody(parsed)
    expect(body.regime).toBe('old')
    expect(body.inputs).toMatchObject({ salary: '1500000', sec_80c: '150000', tds: '0' })
    expect(body.inputs).not.toHaveProperty('regime')
  })

  it('rejects salary parts above gross salary, on the right field', () => {
    const r = schema.safeParse({ ...toForm('new', inputs()), salary: '100', basic_salary: '200' })
    expect(r.success).toBe(false)
    expect(r.error?.issues[0]?.path).toEqual(['basic_salary'])
  })

  it('rejects amounts that are not money', () => {
    expect(schema.safeParse({ ...toForm('new', inputs()), salary: '-5' }).success).toBe(false)
  })
})
