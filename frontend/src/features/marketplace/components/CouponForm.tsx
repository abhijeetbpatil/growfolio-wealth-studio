import { zodResolver } from '@hookform/resolvers/zod'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { z } from 'zod'

import { CheckboxField } from '@/components/shared/CheckboxField'
import { FormError } from '@/components/shared/FormError'
import { FormField } from '@/components/shared/FormField'
import { TextareaField } from '@/components/shared/TextareaField'
import { FormActions } from '@/features/wealth/components/EntitySheet'
import { isoDate, isoDay, optionalMoney, orNull, str } from '@/features/wealth/forms'
import { applyServerErrors } from '@/lib/errors'

import { useSaveCoupon } from '../hooks/useCatalogueAdmin'
import type { Coupon } from '../types'

const MAX_EMAILS = 500
const wholeNumber = (min: number, max: number, msg: string) =>
  z
    .string()
    .trim()
    .regex(/^\d+$/, msg)
    .refine((v) => Number(v) >= min && Number(v) <= max, msg)

const schema = z.object({
  code: z
    .string()
    .trim()
    .regex(/^[A-Za-z0-9_-]{3,30}$/, '3 to 30 letters, numbers, hyphens or underscores'),
  description: z.string().trim().max(255),
  percent_off: wholeNumber(1, 100, 'Enter a whole number from 1 to 100'),
  max_discount: optionalMoney,
  max_uses: z.union([z.literal(''), wholeNumber(1, 1_000_000, 'Enter a whole number above 0')]),
  expires_on: isoDate,
  allowed_emails: z
    .string()
    .transform((s) =>
      s
        .split(/[\s,;]+/)
        .map((e) => e.trim().toLowerCase())
        .filter(Boolean),
    )
    .refine((list) => list.length <= MAX_EMAILS, `Add up to ${MAX_EMAILS} addresses`)
    .refine(
      (list) => list.every((e) => z.email().safeParse(e).success),
      'One of these isn’t an email address',
    ),
  is_active: z.boolean(),
})
type Values = z.input<typeof schema>
const FIELDS = Object.keys(schema.shape) as (keyof Values)[]

type Props = { coupon?: Coupon; tenant?: string; onDone: () => void }

export function CouponForm({ coupon, tenant, onDone }: Props) {
  const save = useSaveCoupon()
  const [formError, setFormError] = useState<string | null>(null)
  const today = new Date()
  const inAMonth = new Date(today.getFullYear(), today.getMonth() + 1, today.getDate())
  const { register, handleSubmit, setError, formState } = useForm<
    Values,
    unknown,
    z.output<typeof schema>
  >({
    resolver: zodResolver(schema),
    defaultValues: {
      code: str(coupon?.code),
      description: str(coupon?.description),
      percent_off: str(coupon?.percent_off),
      max_discount: str(coupon?.max_discount),
      max_uses: str(coupon?.max_uses),
      expires_on: coupon?.expires_on ?? isoDay(inAMonth),
      allowed_emails: (coupon?.allowed_emails ?? []).join('\n'),
      is_active: coupon?.is_active ?? true,
    },
  })
  const e = formState.errors

  const onSubmit = handleSubmit(async ({ code, ...v }) => {
    setFormError(null)
    // Blank optional fields go as null, which also clears them on edit.
    const body = {
      description: orNull(v.description),
      percent_off: Number(v.percent_off),
      max_discount: orNull(v.max_discount),
      max_uses: v.max_uses ? Number(v.max_uses) : null,
      expires_on: v.expires_on,
      allowed_emails: v.allowed_emails.length ? v.allowed_emails : null,
      is_active: v.is_active,
    }
    try {
      await save.mutateAsync(
        coupon ? { id: coupon.id, body } : { id: null, tenant, body: { ...body, code } },
      )
      onDone()
    } catch (err) {
      setFormError(applyServerErrors(err, setError, FIELDS))
    }
  })

  return (
    <form onSubmit={onSubmit} noValidate className="grid gap-5">
      <FormError message={formError} />
      <FormField
        label="Code"
        hint={
          coupon
            ? 'Codes can’t change once created, since they may already be shared.'
            : 'What shoppers type at checkout. Saved in capitals.'
        }
        readOnly={!!coupon}
        autoComplete="off"
        spellCheck={false}
        className="uppercase"
        error={e.code}
        {...register('code')}
      />
      <FormField
        label="Description (optional)"
        placeholder="e.g. Diwali offer for existing clients"
        error={e.description}
        {...register('description')}
      />
      <div className="grid gap-5 sm:grid-cols-2">
        <FormField
          label="Discount (%)"
          inputMode="numeric"
          autoComplete="off"
          error={e.percent_off}
          {...register('percent_off')}
        />
        <FormField
          label="Largest discount (₹, optional)"
          inputMode="decimal"
          autoComplete="off"
          error={e.max_discount}
          {...register('max_discount')}
        />
        <FormField
          label="Total uses allowed (optional)"
          inputMode="numeric"
          autoComplete="off"
          hint="Each shopper can use a coupon once."
          error={e.max_uses}
          {...register('max_uses')}
        />
        <FormField
          label="Valid until"
          type="date"
          error={e.expires_on}
          {...register('expires_on')}
        />
      </div>
      <TextareaField
        label="Only for these emails (optional)"
        hint="One per line. Leave blank to let anyone in the tenant use it."
        rows={3}
        spellCheck={false}
        error={e.allowed_emails}
        {...register('allowed_emails')}
      />
      <CheckboxField label="Coupon can be used" {...register('is_active')} />
      <FormActions
        pending={formState.isSubmitting}
        label={coupon ? 'Save changes' : 'Add coupon'}
        onCancel={onDone}
      />
    </form>
  )
}
