import { zodResolver } from '@hookform/resolvers/zod'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { z } from 'zod'

import { FormError } from '@/components/shared/FormError'
import { FormField } from '@/components/shared/FormField'
import { NativeSelect } from '@/components/shared/NativeSelect'
import { applyServerErrors } from '@/lib/errors'

import {
  isoDate,
  isoDay,
  money,
  name,
  optionalMoney,
  optionalText,
  orNull,
  percent,
  str,
} from '../forms'
import { useCreateGoal, useUpdateGoal } from '../hooks/useWealth'
import { GOAL_TYPE_LABEL, options, PRIORITY_LABEL } from '../labels'
import type { Goal, GoalPriority, GoalTemplate, GoalType } from '../types'
import { FormActions } from './EntitySheet'

const schema = z.object({
  goal_type: z.string().min(1),
  name,
  priority: z.string().min(1),
  target_amount: money.refine((v) => Number(v) > 0, 'Enter an amount above zero'),
  target_date: isoDate,
  current_amount: optionalMoney,
  monthly_contribution: optionalMoney,
  expected_return_pct: percent,
  notes: optionalText(1000),
})
type Values = z.input<typeof schema>
const FIELDS = Object.keys(schema.shape) as (keyof Values)[]

type Props = { goal?: Goal; template?: GoalTemplate; onDone: () => void }

export function GoalForm({ goal, template, onDone }: Props) {
  const create = useCreateGoal()
  const update = useUpdateGoal()
  const [formError, setFormError] = useState<string | null>(null)
  const tomorrow = new Date()
  tomorrow.setDate(tomorrow.getDate() + 1)
  const start = goal ?? template
  const { register, handleSubmit, setError, formState } = useForm<
    Values,
    unknown,
    z.output<typeof schema>
  >({
    resolver: zodResolver(schema),
    defaultValues: {
      goal_type: start?.goal_type ?? 'other',
      name: str(start?.name),
      priority: start?.priority ?? 'medium',
      target_amount: str(start?.target_amount),
      target_date: start?.target_date ?? '',
      current_amount: str(goal?.current_amount),
      monthly_contribution: str(goal?.monthly_contribution),
      expected_return_pct: str(goal?.expected_return_pct),
      notes: str(goal?.notes),
    },
  })
  const e = formState.errors

  const onSubmit = handleSubmit(async (v) => {
    setFormError(null)
    const body = {
      goal_type: v.goal_type as GoalType,
      name: v.name,
      priority: v.priority as GoalPriority,
      target_amount: v.target_amount,
      target_date: v.target_date,
      current_amount: v.current_amount || '0',
      monthly_contribution: v.monthly_contribution || '0',
      expected_return_pct: orNull(v.expected_return_pct),
      notes: orNull(v.notes),
    }
    try {
      await (goal ? update.mutateAsync({ id: goal.id, body }) : create.mutateAsync(body))
      onDone()
    } catch (err) {
      setFormError(applyServerErrors(err, setError, FIELDS))
    }
  })

  return (
    <form onSubmit={onSubmit} noValidate className="grid gap-5">
      <FormError message={formError} />
      <FormField
        label="Goal"
        placeholder="e.g. Aarav’s college"
        error={e.name}
        {...register('name')}
      />
      <div className="grid gap-5 sm:grid-cols-2">
        <NativeSelect
          label="Type"
          emptyLabel={null}
          options={options(GOAL_TYPE_LABEL)}
          {...register('goal_type')}
        />
        <NativeSelect
          label="Priority"
          emptyLabel={null}
          options={options(PRIORITY_LABEL)}
          {...register('priority')}
        />
      </div>
      <div className="grid gap-5 sm:grid-cols-2">
        <FormField
          label="Amount needed (₹)"
          inputMode="decimal"
          autoComplete="off"
          hint="What it will cost then, not today."
          error={e.target_amount}
          {...register('target_amount')}
        />
        <FormField
          label="Needed by"
          type="date"
          min={isoDay(tomorrow)}
          error={e.target_date}
          {...register('target_date')}
        />
      </div>
      <div className="grid gap-5 sm:grid-cols-2">
        <FormField
          label="Saved so far (₹)"
          inputMode="decimal"
          autoComplete="off"
          error={e.current_amount}
          {...register('current_amount')}
        />
        <FormField
          label="Adding each month (₹)"
          inputMode="decimal"
          autoComplete="off"
          error={e.monthly_contribution}
          {...register('monthly_contribution')}
        />
      </div>
      <FormField
        label="Expected return (% a year, optional)"
        inputMode="decimal"
        autoComplete="off"
        hint="Leave blank to use 6% up to 3 years away, 9% up to 7, and 12% beyond."
        error={e.expected_return_pct}
        {...register('expected_return_pct')}
      />
      <FormField label="Notes (optional)" error={e.notes} {...register('notes')} />
      <FormActions
        pending={formState.isSubmitting}
        label={goal ? 'Save changes' : 'Add goal'}
        onCancel={onDone}
      />
    </form>
  )
}
