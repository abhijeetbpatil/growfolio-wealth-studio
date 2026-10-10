import { zodResolver } from '@hookform/resolvers/zod'
import { useState } from 'react'
import { useForm, useWatch } from 'react-hook-form'
import { z } from 'zod'

import { FormError } from '@/components/shared/FormError'
import { FormField } from '@/components/shared/FormField'
import { NativeSelect } from '@/components/shared/NativeSelect'
import { applyServerErrors } from '@/lib/errors'

import { isoDate, money, name, optionalDate, optionalText, orNull, str } from '../forms'
import { useCreatePolicy, useUpdatePolicy } from '../hooks/useWealth'
import { options, POLICY_TYPE_LABEL } from '../labels'
import type { Policy, PolicyType } from '../types'
import { FormActions } from './EntitySheet'

const schema = z
  .object({
    policy_type: z.string().min(1),
    insurer: name,
    plan_name: optionalText(120),
    policy_number: optionalText(60),
    sum_insured: money.refine((v) => Number(v) > 0, 'Enter an amount above zero'),
    annual_premium: money,
    start_date: isoDate,
    end_date: optionalDate,
    members_covered: z.union([
      z.literal(''),
      z
        .string()
        .regex(/^\d{1,2}$/, 'Enter 1 to 20')
        .refine((v) => +v >= 1 && +v <= 20, 'Enter 1 to 20'),
    ]),
    notes: optionalText(1000),
  })
  // yyyy-mm-dd strings compare correctly as text.
  .refine((v) => !v.end_date || v.end_date > v.start_date, {
    path: ['end_date'],
    message: 'End date must be after the start date',
  })
type Values = z.input<typeof schema>
const FIELDS = [
  'policy_type',
  'insurer',
  'plan_name',
  'policy_number',
  'sum_insured',
  'annual_premium',
  'start_date',
  'end_date',
  'members_covered',
  'notes',
] as const

export function PolicyForm({ policy, onDone }: { policy?: Policy; onDone: () => void }) {
  const create = useCreatePolicy()
  const update = useUpdatePolicy()
  const [formError, setFormError] = useState<string | null>(null)
  const { register, handleSubmit, setError, formState, control } = useForm<
    Values,
    unknown,
    z.output<typeof schema>
  >({
    resolver: zodResolver(schema),
    defaultValues: {
      policy_type: policy?.policy_type ?? 'health',
      insurer: str(policy?.insurer),
      plan_name: str(policy?.plan_name),
      policy_number: str(policy?.policy_number),
      sum_insured: str(policy?.sum_insured),
      annual_premium: str(policy?.annual_premium),
      start_date: policy?.start_date ?? '',
      end_date: str(policy?.end_date),
      members_covered: str(policy?.members_covered),
      notes: str(policy?.notes),
    },
  })
  const e = formState.errors
  const isHealth = useWatch({ control, name: 'policy_type' }) === 'health'

  const onSubmit = handleSubmit(async (v) => {
    setFormError(null)
    const body = {
      policy_type: v.policy_type as PolicyType,
      insurer: v.insurer,
      plan_name: orNull(v.plan_name),
      policy_number: orNull(v.policy_number),
      sum_insured: v.sum_insured,
      annual_premium: v.annual_premium,
      start_date: v.start_date,
      end_date: orNull(v.end_date),
      members_covered: v.members_covered ? Number(v.members_covered) : null,
      notes: orNull(v.notes),
    }
    try {
      await (policy ? update.mutateAsync({ id: policy.id, body }) : create.mutateAsync(body))
      onDone()
    } catch (err) {
      setFormError(applyServerErrors(err, setError, FIELDS))
    }
  })

  return (
    <form onSubmit={onSubmit} noValidate className="grid gap-5">
      <FormError message={formError} />
      <NativeSelect
        label="Cover type"
        emptyLabel={null}
        options={options(POLICY_TYPE_LABEL)}
        {...register('policy_type')}
      />
      <FormField
        label="Insurer"
        placeholder="e.g. HDFC Life"
        error={e.insurer}
        {...register('insurer')}
      />
      <div className="grid gap-5 sm:grid-cols-2">
        <FormField label="Plan (optional)" error={e.plan_name} {...register('plan_name')} />
        <FormField
          label="Policy number (optional)"
          autoComplete="off"
          error={e.policy_number}
          {...register('policy_number')}
        />
      </div>
      <div className="grid gap-5 sm:grid-cols-2">
        <FormField
          label="Sum insured (₹)"
          inputMode="decimal"
          autoComplete="off"
          error={e.sum_insured}
          {...register('sum_insured')}
        />
        <FormField
          label="Yearly premium (₹)"
          inputMode="decimal"
          autoComplete="off"
          error={e.annual_premium}
          {...register('annual_premium')}
        />
      </div>
      <div className="grid gap-5 sm:grid-cols-2">
        <FormField label="Starts" type="date" error={e.start_date} {...register('start_date')} />
        <FormField
          label="Ends or renews (optional)"
          type="date"
          error={e.end_date}
          {...register('end_date')}
        />
      </div>
      {isHealth ? (
        <FormField
          label="People covered (optional)"
          inputMode="numeric"
          error={e.members_covered}
          {...register('members_covered')}
        />
      ) : null}
      <FormField label="Notes (optional)" error={e.notes} {...register('notes')} />
      <FormActions
        pending={formState.isSubmitting}
        label={policy ? 'Save changes' : 'Add policy'}
        onCancel={onDone}
      />
    </form>
  )
}
