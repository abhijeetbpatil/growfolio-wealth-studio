import { ChevronDown } from 'lucide-react'
import { useId, type ReactNode } from 'react'
import type { UseFormReturn } from 'react-hook-form'

import { FormField } from '@/components/shared/FormField'
import { NativeSelect } from '@/components/shared/NativeSelect'

import { LABELS, type MoneyField, type Values } from '../form'
import type { TaxYear } from '../types'

type Flag = 'resident' | 'metro' | 'presumptive_business' | 'parents_senior'
type Section = {
  title: string
  note?: string
  fields: (MoneyField | Flag)[]
}

const SECTIONS: Section[] = [
  {
    title: 'Salary and rent',
    fields: [
      'salary',
      'basic_salary',
      'hra_received',
      'rent_paid',
      'metro',
      'professional_tax',
      'employer_nps',
    ],
  },
  {
    title: 'Business and property',
    fields: [
      'business_income',
      'presumptive_business',
      'let_out_rent',
      'let_out_interest',
      'self_occupied_interest',
    ],
  },
  {
    title: 'Interest and other income',
    fields: ['savings_interest', 'deposit_interest', 'dividends', 'other_income'],
  },
  {
    title: 'Capital gains this year',
    note: 'Gains after costs. Losses aren’t carried forward here.',
    fields: ['stcg_equity', 'ltcg_equity', 'stcg_other', 'ltcg_other'],
  },
  {
    title: 'Deductions',
    note: 'These count only in the old regime.',
    fields: [
      'sec_80c',
      'sec_80ccd_1b',
      'health_premium_self',
      'health_premium_parents',
      'parents_senior',
      'education_loan_interest',
      'donations',
      'other_deductions',
    ],
  },
  { title: 'Tax already paid', fields: ['tds', 'advance_tax_paid'] },
]

const FLAG_TEXT: Record<Flag, { label: string; hint?: (y: TaxYear) => string }> = {
  resident: { label: 'I’m resident in India this year' },
  metro: {
    label: 'I rent in a 50% HRA city',
    hint: (y) => `For ${y.label}: ${y.hra_metro_cities.join(', ')}`,
  },
  presumptive_business: {
    label: 'Taxed on presumptive income (44AD or 44ADA)',
    hint: () => 'Pays all advance tax by 15 March',
  },
  parents_senior: { label: 'A parent I insure is 60 or over' },
}

const AGE_OPTIONS = [
  { value: 'under_60', label: 'Under 60' },
  { value: 'senior', label: '60 to 79' },
  { value: 'super_senior', label: '80 or over' },
] as const

const isFlag = (f: MoneyField | Flag): f is Flag => f in FLAG_TEXT

/** Every input the planner takes, grouped the way an ITR asks for them. */
export function TaxInputsForm({ form, year }: { form: UseFormReturn<Values>; year: TaxYear }) {
  const {
    register,
    formState: { errors, defaultValues },
  } = form
  // Open what's relevant from the start: salary, plus any section that already has figures.
  const hasValues = (s: Section) =>
    s.fields.some((f) => {
      const v = defaultValues?.[f]
      return typeof v === 'string' ? v !== '' : v === true && f !== 'resident'
    })

  return (
    <div className="grid gap-3">
      <fieldset className="grid gap-4 rounded-lg border bg-card p-5 sm:grid-cols-2">
        <legend className="px-1 font-semibold">About you</legend>
        <NativeSelect
          label="Your age during the year"
          options={AGE_OPTIONS}
          emptyLabel={null}
          {...register('age_group')}
        />
        <Check label={FLAG_TEXT.resident.label} {...register('resident')} className="sm:pt-7" />
      </fieldset>

      {SECTIONS.map((s, i) => (
        <details
          key={s.title}
          open={i === 0 || hasValues(s)}
          className="group rounded-lg border bg-card"
        >
          <summary className="flex cursor-pointer list-none items-center justify-between gap-3 rounded-lg px-5 py-4 font-semibold outline-none focus-visible:ring-[3px] focus-visible:ring-ring/50 [&::-webkit-details-marker]:hidden">
            {s.title}
            <ChevronDown
              className="size-4 shrink-0 text-muted-foreground transition-transform group-open:rotate-180 motion-reduce:transition-none"
              aria-hidden
            />
          </summary>
          <div className="grid gap-4 border-t px-5 pt-4 pb-5 sm:grid-cols-2">
            {s.note ? (
              <p className="text-sm text-muted-foreground sm:col-span-2">{s.note}</p>
            ) : null}
            {s.fields.map((f) =>
              isFlag(f) ? (
                <Check
                  key={f}
                  label={FLAG_TEXT[f].label}
                  hint={FLAG_TEXT[f].hint?.(year)}
                  className="sm:col-span-2"
                  {...register(f)}
                />
              ) : (
                <FormField
                  key={f}
                  label={`${LABELS[f].label} (₹)`}
                  hint={LABELS[f].hint?.(year)}
                  error={errors[f]}
                  inputMode="decimal"
                  autoComplete="off"
                  placeholder="0"
                  {...register(f)}
                />
              ),
            )}
          </div>
        </details>
      ))}
    </div>
  )
}

function Check({
  label,
  hint,
  className,
  ...input
}: { label: string; hint?: string; className?: string } & ReturnType<
  UseFormReturn<Values>['register']
>): ReactNode {
  const id = useId()
  return (
    <div className={className}>
      <label className="flex items-start gap-2.5 text-sm font-medium">
        <input
          type="checkbox"
          className="mt-0.5 size-4 shrink-0 accent-primary"
          aria-describedby={hint ? `${id}-hint` : undefined}
          {...input}
        />
        {label}
      </label>
      {hint ? (
        <p id={`${id}-hint`} className="mt-1 pl-6.5 text-sm text-muted-foreground">
          {hint}
        </p>
      ) : null}
    </div>
  )
}
