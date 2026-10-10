import { zodResolver } from '@hookform/resolvers/zod'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { z } from 'zod'

import { FormError } from '@/components/shared/FormError'
import { FormField } from '@/components/shared/FormField'
import { NativeSelect } from '@/components/shared/NativeSelect'
import { applyServerErrors } from '@/lib/errors'

import { money, name, optionalText, orNull, str } from '../forms'
import { useCreateItem, useUpdateItem } from '../hooks/useWealth'
import { ASSET_CATEGORIES, CATEGORY_LABEL, LIABILITY_CATEGORIES, options } from '../labels'
import type { ItemKind, NetWorthCategory, NetWorthItem } from '../types'
import { FormActions } from './EntitySheet'

const schema = z.object({
  category: z.string().min(1, 'Choose a category'),
  name,
  amount: money,
  notes: optionalText(1000),
})
type Values = z.input<typeof schema>
const FIELDS = ['category', 'name', 'amount', 'notes'] as const

type Props = { kind: ItemKind; item?: NetWorthItem; onDone: () => void }

export function ItemForm({ kind, item, onDone }: Props) {
  const create = useCreateItem()
  const update = useUpdateItem()
  const [formError, setFormError] = useState<string | null>(null)
  const { register, handleSubmit, setError, formState } = useForm<
    Values,
    unknown,
    z.output<typeof schema>
  >({
    resolver: zodResolver(schema),
    defaultValues: {
      category: item?.category ?? (kind === 'asset' ? 'cash' : 'home_loan'),
      name: str(item?.name),
      amount: str(item?.amount),
      notes: str(item?.notes),
    },
  })
  const e = formState.errors

  const onSubmit = handleSubmit(async (v) => {
    setFormError(null)
    const body = {
      category: v.category as NetWorthCategory,
      name: v.name,
      amount: v.amount,
      notes: orNull(v.notes),
    }
    try {
      await (item ? update.mutateAsync({ id: item.id, body }) : create.mutateAsync(body))
      onDone()
    } catch (err) {
      setFormError(applyServerErrors(err, setError, FIELDS))
    }
  })

  const isAsset = kind === 'asset'
  return (
    <form onSubmit={onSubmit} noValidate className="grid gap-5">
      <FormError message={formError} />
      <NativeSelect
        label="Category"
        emptyLabel={null}
        options={options(CATEGORY_LABEL, isAsset ? ASSET_CATEGORIES : LIABILITY_CATEGORIES)}
        error={e.category?.message}
        {...register('category')}
      />
      <FormField
        label="Name"
        placeholder={isAsset ? 'e.g. HDFC savings account' : 'e.g. SBI home loan'}
        error={e.name}
        {...register('name')}
      />
      <FormField
        label={isAsset ? 'Current value (₹)' : 'Amount outstanding (₹)'}
        inputMode="decimal"
        autoComplete="off"
        error={e.amount}
        {...register('amount')}
      />
      <FormField label="Notes (optional)" error={e.notes} {...register('notes')} />
      <FormActions
        pending={formState.isSubmitting}
        label={item ? 'Save changes' : isAsset ? 'Add asset' : 'Add debt'}
        onCancel={onDone}
      />
    </form>
  )
}
