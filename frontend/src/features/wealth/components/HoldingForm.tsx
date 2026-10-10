import { zodResolver } from '@hookform/resolvers/zod'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { z } from 'zod'

import { FormError } from '@/components/shared/FormError'
import { FormField } from '@/components/shared/FormField'
import { NativeSelect } from '@/components/shared/NativeSelect'
import { applyServerErrors } from '@/lib/errors'

import { isoDate, isoDay, money, name, optionalText, orNull, str } from '../forms'
import { useCreateHolding, useUpdateHolding } from '../hooks/useWealth'
import { ASSET_TYPE_LABEL, options } from '../labels'
import type { AssetType, Holding } from '../types'
import { FormActions } from './EntitySheet'

const schema = z.object({
  asset_type: z.string().min(1, 'Choose a type'),
  name,
  amount_invested: money,
  current_value: money,
  purchase_date: isoDate,
  platform: optionalText(100),
  notes: optionalText(1000),
})
type Values = z.input<typeof schema>
const FIELDS = [
  'asset_type',
  'name',
  'amount_invested',
  'current_value',
  'purchase_date',
  'platform',
  'notes',
] as const

export function HoldingForm({ holding, onDone }: { holding?: Holding; onDone: () => void }) {
  const create = useCreateHolding()
  const update = useUpdateHolding()
  const [formError, setFormError] = useState<string | null>(null)
  const today = isoDay(new Date())
  const { register, handleSubmit, setError, formState } = useForm<
    Values,
    unknown,
    z.output<typeof schema>
  >({
    resolver: zodResolver(schema),
    defaultValues: {
      asset_type: holding?.asset_type ?? 'mutual_fund',
      name: str(holding?.name),
      amount_invested: str(holding?.amount_invested),
      current_value: str(holding?.current_value),
      purchase_date: holding?.purchase_date ?? today,
      platform: str(holding?.platform),
      notes: str(holding?.notes),
    },
  })
  const e = formState.errors

  const onSubmit = handleSubmit(async (v) => {
    setFormError(null)
    const body = {
      ...v,
      asset_type: v.asset_type as AssetType,
      platform: orNull(v.platform),
      notes: orNull(v.notes),
    }
    try {
      await (holding ? update.mutateAsync({ id: holding.id, body }) : create.mutateAsync(body))
      onDone()
    } catch (err) {
      setFormError(applyServerErrors(err, setError, FIELDS))
    }
  })

  return (
    <form onSubmit={onSubmit} noValidate className="grid gap-5">
      <FormError message={formError} />
      <NativeSelect
        label="Type"
        emptyLabel={null}
        options={options(ASSET_TYPE_LABEL)}
        {...register('asset_type')}
      />
      <FormField
        label="Name"
        placeholder="e.g. Nifty 50 index fund"
        error={e.name}
        {...register('name')}
      />
      <div className="grid gap-5 sm:grid-cols-2">
        <FormField
          label="Amount invested (₹)"
          inputMode="decimal"
          autoComplete="off"
          error={e.amount_invested}
          {...register('amount_invested')}
        />
        <FormField
          label="Current value (₹)"
          inputMode="decimal"
          autoComplete="off"
          error={e.current_value}
          {...register('current_value')}
        />
      </div>
      <FormField
        label="Invested on"
        type="date"
        max={today}
        hint="For several purchases, use the date of the first."
        error={e.purchase_date}
        {...register('purchase_date')}
      />
      <FormField
        label="Held with (optional)"
        placeholder="e.g. Zerodha, bank, post office"
        error={e.platform}
        {...register('platform')}
      />
      <FormField label="Notes (optional)" error={e.notes} {...register('notes')} />
      <FormActions
        pending={formState.isSubmitting}
        label={holding ? 'Save changes' : 'Add holding'}
        onCancel={onDone}
      />
    </form>
  )
}
