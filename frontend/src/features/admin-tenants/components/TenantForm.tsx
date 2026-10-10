import { zodResolver } from '@hookform/resolvers/zod'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { z } from 'zod'

import { FormError } from '@/components/shared/FormError'
import { FormField } from '@/components/shared/FormField'
import { TextareaField } from '@/components/shared/TextareaField'
import { FormActions } from '@/features/wealth/components/EntitySheet'
import { orNull, str } from '@/features/wealth/forms'
import { applyServerErrors } from '@/lib/errors'

import { useSaveTenant } from '../hooks/useTenants'
import type { Tenant } from '../types'

const text = (max: number) => z.string().trim().min(1, 'Required').max(max)
const optional = (max: number) => z.string().trim().max(max)

const schema = z.object({
  slug: z
    .string()
    .trim()
    .regex(
      /^[A-Za-z0-9][A-Za-z0-9-]{1,61}[A-Za-z0-9]$/,
      '3 to 63 letters, numbers or hyphens, not starting or ending with a hyphen',
    ),
  name: text(255),
  description: optional(1000),
  logo_url: z.union([
    z.literal(''),
    z.url({ protocol: /^https$/, error: 'Enter a full https:// address' }).max(500),
  ]),
  owner_first_name: text(100),
  owner_last_name: text(100),
  owner_email: z.email('Enter a valid email address'),
  owner_phone: z.union([
    z.literal(''),
    z
      .string()
      .trim()
      .regex(/^\+?[0-9 ()-]{6,20}$/, 'Enter a phone number like +91 98200 00000'),
  ]),
  address_line1: text(255),
  address_line2: optional(255),
  city: text(100),
  state: text(100),
  country: text(100),
  postal_code: z.string().trim().min(3, 'Enter a postal code').max(20),
})
type Values = z.input<typeof schema>
const FIELDS = Object.keys(schema.shape) as (keyof Values)[]

export function TenantForm({ tenant, onDone }: { tenant?: Tenant; onDone: () => void }) {
  const save = useSaveTenant()
  const [formError, setFormError] = useState<string | null>(null)
  const { register, handleSubmit, setError, formState } = useForm<
    Values,
    unknown,
    z.output<typeof schema>
  >({
    resolver: zodResolver(schema),
    defaultValues: {
      slug: str(tenant?.slug),
      name: str(tenant?.name),
      description: str(tenant?.description),
      logo_url: str(tenant?.logo_url),
      owner_first_name: str(tenant?.owner_first_name),
      owner_last_name: str(tenant?.owner_last_name),
      owner_email: str(tenant?.owner_email),
      owner_phone: str(tenant?.owner_phone),
      address_line1: str(tenant?.address_line1),
      address_line2: str(tenant?.address_line2),
      city: str(tenant?.city),
      state: str(tenant?.state),
      country: tenant?.country ?? 'India',
      postal_code: str(tenant?.postal_code),
    },
  })
  const e = formState.errors

  const onSubmit = handleSubmit(async ({ slug, ...v }) => {
    setFormError(null)
    const body = {
      ...v,
      description: orNull(v.description),
      logo_url: orNull(v.logo_url),
      owner_phone: orNull(v.owner_phone),
      address_line2: orNull(v.address_line2),
    }
    try {
      await save.mutateAsync(
        tenant ? { id: tenant.id, body } : { id: null, body: { ...body, slug } },
      )
      onDone()
    } catch (err) {
      setFormError(applyServerErrors(err, setError, FIELDS))
    }
  })

  return (
    <form onSubmit={onSubmit} noValidate className="grid gap-5">
      <FormError message={formError} />
      <FormField label="Name" error={e.name} {...register('name')} />
      <FormField
        label="Short name"
        hint={
          tenant
            ? 'Fixed once the tenant is created.'
            : 'Used in addresses and settings. It can’t be changed later.'
        }
        readOnly={!!tenant}
        autoComplete="off"
        spellCheck={false}
        error={e.slug}
        {...register('slug')}
      />
      <TextareaField
        label="Description (optional)"
        rows={2}
        error={e.description}
        {...register('description')}
      />
      <FormField
        label="Logo address (optional)"
        type="url"
        placeholder="https://"
        error={e.logo_url}
        {...register('logo_url')}
      />

      <fieldset className="grid gap-5">
        <legend className="mb-1 font-semibold">Owner</legend>
        <div className="grid gap-5 sm:grid-cols-2">
          <FormField
            label="First name"
            autoComplete="off"
            error={e.owner_first_name}
            {...register('owner_first_name')}
          />
          <FormField
            label="Last name"
            autoComplete="off"
            error={e.owner_last_name}
            {...register('owner_last_name')}
          />
        </div>
        <FormField
          label="Email"
          type="email"
          autoComplete="off"
          error={e.owner_email}
          {...register('owner_email')}
        />
        <FormField
          label="Phone (optional)"
          type="tel"
          autoComplete="off"
          error={e.owner_phone}
          {...register('owner_phone')}
        />
      </fieldset>

      <fieldset className="grid gap-5">
        <legend className="mb-1 font-semibold">Address</legend>
        <FormField label="Address line 1" error={e.address_line1} {...register('address_line1')} />
        <FormField
          label="Address line 2 (optional)"
          error={e.address_line2}
          {...register('address_line2')}
        />
        <div className="grid gap-5 sm:grid-cols-2">
          <FormField label="City" error={e.city} {...register('city')} />
          <FormField label="State" error={e.state} {...register('state')} />
          <FormField label="Country" error={e.country} {...register('country')} />
          <FormField label="Postal code" error={e.postal_code} {...register('postal_code')} />
        </div>
      </fieldset>
      <FormActions
        pending={formState.isSubmitting}
        label={tenant ? 'Save changes' : 'Add tenant'}
        onCancel={onDone}
      />
    </form>
  )
}
