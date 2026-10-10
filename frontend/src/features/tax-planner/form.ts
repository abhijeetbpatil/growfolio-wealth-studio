import { z } from 'zod'

import { optionalMoney } from '@/features/wealth/forms'

import type { TaxInputs, TaxPlanIn, TaxYear } from './types'

export const MONEY_FIELDS = [
  'salary',
  'basic_salary',
  'hra_received',
  'rent_paid',
  'professional_tax',
  'employer_nps',
  'business_income',
  'let_out_rent',
  'let_out_interest',
  'self_occupied_interest',
  'savings_interest',
  'deposit_interest',
  'dividends',
  'other_income',
  'stcg_equity',
  'ltcg_equity',
  'stcg_other',
  'ltcg_other',
  'sec_80c',
  'sec_80ccd_1b',
  'health_premium_self',
  'health_premium_parents',
  'education_loan_interest',
  'donations',
  'other_deductions',
  'tds',
  'advance_tax_paid',
] as const
export type MoneyField = (typeof MONEY_FIELDS)[number]

const FLAGS = ['resident', 'metro', 'presumptive_business', 'parents_senior'] as const

const amount = (v: string) => Number(v.replace(/,/g, '') || 0)
const notAboveSalary = (field: MoneyField) => ({
  path: [field],
  message: "Can't be more than gross salary",
})
const moneyShape = Object.fromEntries(MONEY_FIELDS.map((f) => [f, optionalMoney])) as Record<
  MoneyField,
  typeof optionalMoney
>

export const schema = z
  .object({
    regime: z.enum(['new', 'old']),
    age_group: z.enum(['under_60', 'senior', 'super_senior']),
    resident: z.boolean(),
    metro: z.boolean(),
    presumptive_business: z.boolean(),
    parents_senior: z.boolean(),
    ...moneyShape,
  })
  // Mirrors the API's check so the live figures never come from an impossible salary.
  .refine((v) => amount(v.basic_salary) <= amount(v.salary), notAboveSalary('basic_salary'))
  .refine((v) => amount(v.hra_received) <= amount(v.salary), notAboveSalary('hra_received'))
  .refine((v) => amount(v.employer_nps) <= amount(v.salary), notAboveSalary('employer_nps'))

export type Values = z.input<typeof schema>
export const FIELDS = ['regime', 'age_group', ...FLAGS, ...MONEY_FIELDS] as const

/** Zero shows as a blank box with a "0" placeholder: 27 zeros would drown the real figures. */
export function toForm(regime: TaxPlanIn['regime'], i: TaxInputs): Values {
  const money = Object.fromEntries(
    MONEY_FIELDS.map((f) => [f, Number(i[f]) === 0 ? '' : String(i[f])]),
  ) as Record<MoneyField, string>
  return {
    regime,
    age_group: i.age_group,
    resident: i.resident,
    metro: i.metro,
    presumptive_business: i.presumptive_business,
    parents_senior: i.parents_senior,
    ...money,
  }
}

export function toBody(v: z.output<typeof schema>): TaxPlanIn {
  const { regime, ...rest } = v
  const inputs: Record<string, unknown> = { ...rest }
  for (const f of MONEY_FIELDS) inputs[f] = v[f] === '' ? '0' : v[f]
  return { regime, inputs: inputs as TaxPlanIn['inputs'] }
}

type FieldText = { label: string; hint?: (y: TaxYear) => string }
const lakh = (v: string) => `₹${(Number(v) / 1e5).toLocaleString('en-IN')} lakh`

export const LABELS: Record<MoneyField, FieldText> = {
  salary: { label: 'Gross salary', hint: () => 'Before tax, including bonus and employer NPS' },
  basic_salary: { label: 'Basic pay plus DA' },
  hra_received: { label: 'HRA received' },
  rent_paid: { label: 'Rent you paid' },
  professional_tax: { label: 'Professional tax' },
  employer_nps: { label: 'Employer NPS contribution', hint: () => 'Section 80CCD(2)' },
  business_income: { label: 'Business or professional profit' },
  let_out_rent: { label: 'Rent received from a let-out home' },
  let_out_interest: { label: 'Home loan interest on that home' },
  self_occupied_interest: {
    label: 'Home loan interest on the home you live in',
    hint: () => 'Counts only in the old regime, up to ₹2 lakh',
  },
  savings_interest: { label: 'Savings account interest' },
  deposit_interest: { label: 'FD, RD and bond interest' },
  dividends: { label: 'Dividends' },
  other_income: { label: 'Any other income' },
  stcg_equity: {
    label: 'Short-term, shares and equity funds',
    hint: () => 'Held 12 months or less',
  },
  ltcg_equity: {
    label: 'Long-term, shares and equity funds',
    hint: (y) => `Held over 12 months. The first ${lakh(y.ltcg_equity_exemption)} is tax-free.`,
  },
  stcg_other: {
    label: 'Short-term, other assets',
    hint: () => 'Taxed at your slab rate, as are debt funds',
  },
  ltcg_other: { label: 'Long-term, other assets', hint: () => 'Property, gold, unlisted shares' },
  sec_80c: {
    label: '80C investments',
    hint: (y) =>
      `EPF, PPF, ELSS, life cover, tuition, home loan principal. Up to ${lakh(y.limit_80c)}.`,
  },
  sec_80ccd_1b: {
    label: 'Your own extra NPS',
    hint: (y) => `80CCD(1B), up to ${formatK(y.limit_80ccd_1b)}`,
  },
  health_premium_self: {
    label: 'Health insurance for your family',
    hint: (y) =>
      `80D, up to ${formatK(y.limit_80d)}, or ${formatK(y.limit_80d_senior)} if you're 60+`,
  },
  health_premium_parents: { label: "Your parents' health insurance" },
  education_loan_interest: { label: 'Education loan interest', hint: () => '80E, no upper limit' },
  donations: { label: 'Donations you can deduct', hint: () => '80G, the eligible amount' },
  other_deductions: { label: 'Other deductions', hint: () => '80DD, 80U, 80EEB and similar' },
  tds: { label: 'TDS and TCS', hint: () => 'From Form 16, 16A or your 26AS' },
  advance_tax_paid: { label: 'Advance tax paid so far' },
}

function formatK(v: string) {
  return `₹${Number(v).toLocaleString('en-IN')}`
}
