import { zodResolver } from '@hookform/resolvers/zod'
import { useState, type ReactNode } from 'react'
import { useForm } from 'react-hook-form'
import { toast } from 'sonner'
import { z } from 'zod'

import { FormError } from '@/components/shared/FormError'
import { FormField } from '@/components/shared/FormField'
import { NativeSelect } from '@/components/shared/NativeSelect'
import { Button } from '@/components/ui/button'
import { applyServerErrors } from '@/lib/errors'

import { useUpdateProfile } from '../hooks/useProfile'
import type { Profile, ProfileUpdate } from '../types'
import { OPTIONS } from './options'

const optional = (schema: z.ZodString) => z.union([z.literal(''), schema])
const money = optional(
  z.string().regex(/^\d{1,14}(\.\d{1,2})?$/, 'Enter an amount like 85000 or 85000.50'),
)
const thisYear = new Date().getFullYear()

const schema = z.object({
  first_name: z.string().trim().min(1, 'Required').max(100),
  last_name: z.string().trim().min(1, 'Required').max(100),
  phone: optional(
    z.string().regex(/^\+?[0-9 ()-]{7,20}$/, 'Enter a phone number with 7–20 digits'),
  ),
  birth_year: optional(
    z.string().refine((v) => /^\d{4}$/.test(v) && +v >= 1900 && +v <= thisYear, {
      message: `Enter a year between 1900 and ${thisYear}`,
    }),
  ),
  gender: z.string(),
  marital_status: z.string(),
  dependents: optional(
    z.string().refine((v) => /^\d{1,2}$/.test(v) && +v <= 20, { message: 'Enter 0 to 20' }),
  ),
  city: z.string().trim().max(100),
  state: z.string().trim().max(100),
  country: z.string().trim().max(100),
  pincode: optional(z.string().regex(/^[A-Za-z0-9 -]{3,12}$/, 'Enter a valid PIN or postal code')),
  employment_type: z.string(),
  employer_type: z.string(),
  industry: z.string().trim().max(100),
  monthly_income: money,
  monthly_expenses: money,
  risk_appetite: z.string(),
  investment_style: z.string(),
})
type Values = z.infer<typeof schema>
type Field = keyof Values
const FIELDS = Object.keys(schema.shape) as Field[]
const INTEGER_FIELDS = new Set<Field>(['birth_year', 'dependents'])

function toValues(p: Profile): Values {
  const out = {} as Values
  for (const f of FIELDS) {
    const v = p[f as keyof Profile]
    out[f] = v === null || v === undefined ? '' : String(v)
  }
  return out
}

/** Only changed fields go to the PATCH; empty inputs clear the field. */
function toPatch(values: Values, dirty: Partial<Record<Field, unknown>>): ProfileUpdate {
  const patch: Record<string, string | number | null> = {}
  for (const f of FIELDS) {
    if (!dirty[f]) continue
    const v = values[f].trim()
    patch[f] = v === '' ? null : INTEGER_FIELDS.has(f) ? Number(v) : v
  }
  return patch as ProfileUpdate
}

export function ProfileForm({ profile }: { profile: Profile }) {
  const update = useUpdateProfile()
  const [formError, setFormError] = useState<string | null>(null)
  const { register, handleSubmit, setError, reset, formState } = useForm<Values>({
    resolver: zodResolver(schema),
    defaultValues: toValues(profile),
  })
  const e = formState.errors

  const onSubmit = handleSubmit(async (values) => {
    setFormError(null)
    const patch = toPatch(values, formState.dirtyFields)
    if (Object.keys(patch).length === 0) return
    try {
      const saved = await update.mutateAsync(patch)
      reset(toValues(saved))
      toast.success('Profile saved')
    } catch (err) {
      setFormError(applyServerErrors(err, setError, FIELDS))
    }
  })

  return (
    <form onSubmit={onSubmit} noValidate className="grid gap-10">
      <FormError message={formError} />

      <Section title="About you">
        <FormField
          label="First name"
          autoComplete="given-name"
          error={e.first_name}
          {...register('first_name')}
        />
        <FormField
          label="Last name"
          autoComplete="family-name"
          error={e.last_name}
          {...register('last_name')}
        />
        <FormField
          label="Birth year"
          inputMode="numeric"
          autoComplete="bday-year"
          error={e.birth_year}
          {...register('birth_year')}
        />
        <FormField
          label="Phone"
          type="tel"
          autoComplete="tel"
          error={e.phone}
          {...register('phone')}
        />
        <NativeSelect label="Gender" options={OPTIONS.gender} {...register('gender')} />
        <NativeSelect
          label="Marital status"
          options={OPTIONS.marital_status}
          {...register('marital_status')}
        />
        <FormField
          label="Dependents"
          inputMode="numeric"
          hint="People who rely on your income."
          error={e.dependents}
          {...register('dependents')}
        />
      </Section>

      <Section title="Where you live">
        <FormField
          label="City"
          autoComplete="address-level2"
          error={e.city}
          {...register('city')}
        />
        <FormField
          label="State"
          autoComplete="address-level1"
          error={e.state}
          {...register('state')}
        />
        <FormField
          label="Country"
          autoComplete="country-name"
          error={e.country}
          {...register('country')}
        />
        <FormField
          label="PIN code"
          autoComplete="postal-code"
          error={e.pincode}
          {...register('pincode')}
        />
      </Section>

      <Section
        title="Work and income"
        description="Used to size goals, emergency funds and tax estimates."
      >
        <NativeSelect
          label="Employment"
          options={OPTIONS.employment_type}
          {...register('employment_type')}
        />
        <NativeSelect
          label="Employer type"
          options={OPTIONS.employer_type}
          {...register('employer_type')}
        />
        <FormField label="Industry" error={e.industry} {...register('industry')} />
        <div className="hidden sm:block" />
        <FormField
          label="Monthly take-home income (₹)"
          inputMode="decimal"
          error={e.monthly_income}
          {...register('monthly_income')}
        />
        <FormField
          label="Monthly expenses (₹)"
          inputMode="decimal"
          error={e.monthly_expenses}
          {...register('monthly_expenses')}
        />
      </Section>

      <Section
        title="Investing"
        description="Shapes the suggestions you see. You can change it any time."
      >
        <NativeSelect
          label="Risk appetite"
          options={OPTIONS.risk_appetite}
          {...register('risk_appetite')}
        />
        <NativeSelect
          label="How you like to invest"
          options={OPTIONS.investment_style}
          {...register('investment_style')}
        />
      </Section>

      <div className="sticky bottom-0 -mx-4 flex items-center gap-3 border-t bg-background/95 px-4 py-3 backdrop-blur sm:-mx-6 sm:px-6">
        <Button type="submit" disabled={!formState.isDirty || formState.isSubmitting}>
          {formState.isSubmitting ? 'Saving…' : 'Save profile'}
        </Button>
        {formState.isDirty ? (
          <Button type="button" variant="ghost" onClick={() => reset()}>
            Discard changes
          </Button>
        ) : null}
      </div>
    </form>
  )
}

function Section({
  title,
  description,
  children,
}: {
  title: string
  description?: string
  children: ReactNode
}) {
  return (
    <fieldset className="grid gap-6 md:grid-cols-[14rem_minmax(0,1fr)]">
      <div>
        <legend className="font-display text-lg font-semibold">{title}</legend>
        {description ? <p className="mt-1 text-sm text-muted-foreground">{description}</p> : null}
      </div>
      <div className="grid gap-5 sm:grid-cols-2">{children}</div>
    </fieldset>
  )
}
