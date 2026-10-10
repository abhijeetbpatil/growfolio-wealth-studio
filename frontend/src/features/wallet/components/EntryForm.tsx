import { zodResolver } from '@hookform/resolvers/zod'
import { useState } from 'react'
import { useForm, useWatch } from 'react-hook-form'
import { toast } from 'sonner'
import { z } from 'zod'

import { FormError } from '@/components/shared/FormError'
import { FormField } from '@/components/shared/FormField'
import { NativeSelect } from '@/components/shared/NativeSelect'
import { Button } from '@/components/ui/button'
import { money } from '@/features/wealth/forms'
import { ApiError } from '@/lib/api/client'
import { applyServerErrors } from '@/lib/errors'
import { formatMoney } from '@/lib/format'

import { usePostEntry } from '../hooks/useWallet'
import { KIND_LABEL } from '../labels'
import type { AdminEntryInput } from '../types'

type Kind = AdminEntryInput['kind']
const KINDS: Kind[] = ['credit', 'debit', 'adjustment']
const HINT: Record<Kind, string> = {
  credit: 'Adds this amount to the balance.',
  debit: 'Takes this amount out. The balance can’t go below zero.',
  adjustment: 'Sets the balance to exactly this amount. Use it to correct mistakes.',
}

const schema = z.object({
  kind: z.enum(KINDS),
  amount: money,
  reason: z.string().trim().min(3, 'Say why, in at least 3 characters').max(255),
})
type Values = z.input<typeof schema>
const FIELDS = Object.keys(schema.shape) as (keyof Values)[]

/** Moves money for one user. Every entry is final; mistakes are fixed with another entry. */
export function EntryForm({ userId, name }: { userId: string; name: string }) {
  const post = usePostEntry()
  const [formError, setFormError] = useState<string | null>(null)
  // Kept across retries of the same entry, so a timeout-then-retry can't post twice.
  const [key, setKey] = useState(() => crypto.randomUUID())
  const { register, handleSubmit, setError, formState, control, reset } = useForm<
    Values,
    unknown,
    z.output<typeof schema>
  >({
    resolver: zodResolver(schema),
    defaultValues: { kind: 'credit', amount: '', reason: '' },
  })
  const kind = useWatch({ control, name: 'kind' })
  const e = formState.errors

  const onSubmit = handleSubmit(async (v) => {
    setFormError(null)
    try {
      const entry = await post.mutateAsync({ userId, body: v, key })
      toast.success(
        `${KIND_LABEL[v.kind]} for ${name}. New balance ${formatMoney(entry.balance_after)}`,
      )
      reset({ kind: v.kind, amount: '', reason: '' })
      setKey(crypto.randomUUID())
    } catch (err) {
      // The server answered, so this attempt is settled; a changed retry needs a fresh key.
      if (err instanceof ApiError) setKey(crypto.randomUUID())
      setFormError(applyServerErrors(err, setError, FIELDS))
    }
  })

  return (
    <form
      onSubmit={onSubmit}
      noValidate
      aria-labelledby="move-money"
      className="grid gap-5 rounded-lg border bg-card p-5"
    >
      <h2 id="move-money" className="text-lg font-semibold">
        Move money
      </h2>
      <FormError message={formError} />
      <div className="grid gap-1.5">
        <NativeSelect
          label="What to do"
          emptyLabel={null}
          options={KINDS.map((k) => ({ value: k, label: KIND_LABEL[k] }))}
          aria-describedby="kind-hint"
          {...register('kind')}
        />
        <p id="kind-hint" className="text-sm text-muted-foreground">
          {HINT[kind]}
        </p>
      </div>
      <FormField
        label={kind === 'adjustment' ? 'New balance (₹)' : 'Amount (₹)'}
        inputMode="decimal"
        autoComplete="off"
        error={e.amount}
        {...register('amount')}
      />
      <FormField
        label="Reason"
        placeholder="e.g. Advisory fee refund, March"
        hint="The user sees this on their statement."
        error={e.reason}
        {...register('reason')}
      />
      <div>
        <Button type="submit" disabled={formState.isSubmitting}>
          {formState.isSubmitting ? 'Saving…' : 'Save entry'}
        </Button>
      </div>
    </form>
  )
}
