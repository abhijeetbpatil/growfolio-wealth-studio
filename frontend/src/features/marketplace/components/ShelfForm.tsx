import { zodResolver } from '@hookform/resolvers/zod'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { z } from 'zod'

import { CheckboxField } from '@/components/shared/CheckboxField'
import { FormError } from '@/components/shared/FormError'
import { FormField } from '@/components/shared/FormField'
import { NativeSelect } from '@/components/shared/NativeSelect'
import { FormActions } from '@/features/wealth/components/EntitySheet'
import { orNull, str } from '@/features/wealth/forms'
import { applyServerErrors } from '@/lib/errors'

import { useSaveShelf } from '../hooks/useCatalogueAdmin'
import { KIND_LABEL, options } from '../labels'
import type { Kind, Shelf } from '../types'

const schema = z.object({
  kind: z.string().min(1),
  name: z.string().trim().min(2, 'Use at least 2 characters').max(100),
  description: z.string().trim().max(1000),
  is_active: z.boolean(),
})
type Values = z.input<typeof schema>
const FIELDS = Object.keys(schema.shape) as (keyof Values)[]

export function ShelfForm({
  shelf,
  tenant,
  onDone,
}: {
  shelf?: Shelf
  tenant?: string
  onDone: () => void
}) {
  const save = useSaveShelf()
  const [formError, setFormError] = useState<string | null>(null)
  const { register, handleSubmit, setError, formState } = useForm<
    Values,
    unknown,
    z.output<typeof schema>
  >({
    resolver: zodResolver(schema),
    defaultValues: {
      kind: shelf?.kind ?? 'sip',
      name: str(shelf?.name),
      description: str(shelf?.description),
      is_active: shelf?.is_active ?? true,
    },
  })
  const e = formState.errors

  const onSubmit = handleSubmit(async (v) => {
    setFormError(null)
    const body = { ...v, kind: v.kind as Kind, description: orNull(v.description) }
    try {
      await save.mutateAsync({ id: shelf?.id ?? null, tenant, body })
      onDone()
    } catch (err) {
      setFormError(applyServerErrors(err, setError, FIELDS))
    }
  })

  return (
    <form onSubmit={onSubmit} noValidate className="grid gap-5">
      <FormError message={formError} />
      <FormField
        label="Shelf name"
        placeholder="e.g. Monthly SIP picks"
        error={e.name}
        {...register('name')}
      />
      <NativeSelect
        label="What it holds"
        emptyLabel={null}
        options={options(KIND_LABEL)}
        {...register('kind')}
      />
      <FormField
        label="Description (optional)"
        error={e.description}
        {...register('description')}
      />
      <CheckboxField
        label="Show this shelf in the shop"
        hint="Hidden shelves keep their picks, but shoppers don’t see them."
        {...register('is_active')}
      />
      <FormActions
        pending={formState.isSubmitting}
        label={shelf ? 'Save changes' : 'Add shelf'}
        onCancel={onDone}
      />
    </form>
  )
}
