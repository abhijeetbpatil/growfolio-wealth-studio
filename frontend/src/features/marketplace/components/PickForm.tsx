import { zodResolver } from '@hookform/resolvers/zod'
import { useState } from 'react'
import { useForm, useWatch } from 'react-hook-form'
import { z } from 'zod'

import { CheckboxField } from '@/components/shared/CheckboxField'
import { FormError } from '@/components/shared/FormError'
import { FormField } from '@/components/shared/FormField'
import { NativeSelect } from '@/components/shared/NativeSelect'
import { TextareaField } from '@/components/shared/TextareaField'
import { recordAiEvent } from '@/features/ai/hooks/useAiAccess'
import type { PickDraft, PickDraftOut } from '@/features/ai/types'
import { FormActions } from '@/features/wealth/components/EntitySheet'
import { isoDate, isoDay, money, str } from '@/features/wealth/forms'
import { applyServerErrors } from '@/lib/errors'

import { useSavePick } from '../hooks/useCatalogueAdmin'
import { CATEGORY_LABEL, options } from '../labels'
import type { AdminPick, Category, Shelf } from '../types'

import { PICK_DRAFT, PickDraftAssist } from './PickDraftAssist'

/** The buyer-only research as plain text, the way the pick page shows it. */
const researchText = (d: PickDraft) =>
  [
    `Why now\n${d.thesis}`,
    `Risks\n${d.risks.map((r) => `• ${r}`).join('\n')}`,
    `When to exit\n${d.exit_plan}`,
  ].join('\n\n')

const MAX_LINKS = 10
const httpsUrl = z.url({ protocol: /^https$/ }).max(500)

const schema = z
  .object({
    type_id: z.string().min(1, 'Choose a shelf'),
    title: z.string().trim().min(3, 'Use at least 3 characters').max(160),
    summary: z.string().trim().min(1, 'Required').max(10_000),
    category: z.string().min(1),
    suggested_amount: money,
    tenure: z.string().trim().min(1, 'Required').max(50),
    expected_return: z.string().trim().min(1, 'Required').max(50),
    list_price: money,
    price: money,
    published_on: isoDate,
    expires_on: isoDate,
    instrument: z.string().trim().min(3, 'Use at least 3 characters').max(160),
    research_notes: z.string().trim().min(1, 'Required').max(10_000),
    links: z
      .string()
      .transform((s) =>
        s
          .split('\n')
          .map((l) => l.trim())
          .filter(Boolean),
      )
      .refine((links) => links.length <= MAX_LINKS, `Add up to ${MAX_LINKS} sources`)
      .refine(
        (links) => links.every((l) => httpsUrl.safeParse(l).success),
        'Each source must be a full https:// address',
      ),
    is_active: z.boolean(),
  })
  .refine((v) => Number(v.price) <= Number(v.list_price), {
    path: ['price'],
    message: 'The offer price can’t be more than the list price',
  })
  .refine((v) => v.expires_on >= v.published_on, {
    path: ['expires_on'],
    message: 'Pick a date on or after the publish date',
  })
type Values = z.input<typeof schema>
const FIELDS = Object.keys(schema.shape) as (keyof Values)[]

type Props = { pick?: AdminPick; shelves: Shelf[]; tenant?: string; onDone: () => void }

export function PickForm({ pick, shelves, tenant, onDone }: Props) {
  const save = useSavePick()
  const [formError, setFormError] = useState<string | null>(null)
  const [drafted, setDrafted] = useState<PickDraftOut | null>(null)
  const today = new Date()
  const inAYear = new Date(today.getFullYear() + 1, today.getMonth(), today.getDate())
  const { register, handleSubmit, setError, setValue, getValues, formState, control } = useForm<
    Values,
    unknown,
    z.output<typeof schema>
  >({
    resolver: zodResolver(schema),
    defaultValues: {
      type_id: pick?.type_id ?? shelves[0]?.id ?? '',
      title: str(pick?.title),
      summary: str(pick?.summary),
      category: pick?.category ?? 'equity',
      suggested_amount: str(pick?.suggested_amount),
      tenure: str(pick?.tenure),
      expected_return: str(pick?.expected_return),
      list_price: str(pick?.list_price),
      price: str(pick?.price),
      published_on: pick?.published_on ?? isoDay(today),
      expires_on: pick?.expires_on ?? isoDay(inAYear),
      instrument: str(pick?.instrument),
      research_notes: str(pick?.research_notes),
      links: (pick?.links ?? []).join('\n'),
      is_active: pick?.is_active ?? true,
    },
  })
  const e = formState.errors
  const shelfId = useWatch({ control, name: 'type_id' })
  const kind = shelves.find((s) => s.id === shelfId)?.kind

  const applyDraft = (out: PickDraftOut, instrument: string) => {
    if (
      getValues('research_notes').trim() &&
      !window.confirm('Replace the title, summary and research with the AI write-up?')
    )
      return
    const d = out.draft
    const opts = { shouldDirty: true, shouldValidate: formState.isSubmitted }
    setValue('title', d.title, opts)
    setValue('summary', d.summary, opts)
    setValue('tenure', d.horizon, opts)
    setValue('instrument', instrument, opts)
    setValue('research_notes', researchText(d), opts)
    setDrafted(out)
  }
  const cancel = () => {
    if (drafted) void recordAiEvent(PICK_DRAFT, 'rejected', drafted.usage_id)
    onDone()
  }

  const onSubmit = handleSubmit(async (v) => {
    setFormError(null)
    try {
      await save.mutateAsync({
        id: pick?.id ?? null,
        tenant,
        body: { ...v, category: v.category as Category },
      })
      if (drafted) {
        const d = drafted.draft
        const kept =
          v.title === d.title.trim() &&
          v.summary === d.summary.trim() &&
          v.research_notes === researchText(d).trim()
        void recordAiEvent(PICK_DRAFT, kept ? 'accepted' : 'edited', drafted.usage_id)
      }
      onDone()
    } catch (err) {
      setFormError(applyServerErrors(err, setError, FIELDS))
    }
  })

  return (
    <div className="grid gap-6">
      {pick ? null : <PickDraftAssist kind={kind} result={drafted} onDraft={applyDraft} />}
      <form onSubmit={onSubmit} noValidate className="grid gap-5">
        <FormError message={formError} />
        <FormField label="Title" error={e.title} {...register('title')} />
        <div className="grid gap-5 sm:grid-cols-2">
          <NativeSelect
            label="Shelf"
            emptyLabel={null}
            options={shelves.map((s) => ({ value: s.id, label: s.name }))}
            error={e.type_id?.message}
            {...register('type_id')}
          />
          <NativeSelect
            label="Asset class"
            emptyLabel={null}
            options={options(CATEGORY_LABEL)}
            {...register('category')}
          />
        </div>
        <TextareaField
          label="Summary"
          hint="Everyone sees this, before they buy."
          rows={3}
          error={e.summary}
          {...register('summary')}
        />

        <fieldset className="grid gap-5">
          <legend className="mb-1 font-semibold">The plan</legend>
          <FormField
            label="Suggested investment (₹)"
            inputMode="decimal"
            autoComplete="off"
            error={e.suggested_amount}
            {...register('suggested_amount')}
          />
          <div className="grid gap-5 sm:grid-cols-2">
            <FormField
              label="Hold for"
              placeholder="e.g. 5+ years"
              error={e.tenure}
              {...register('tenure')}
            />
            <FormField
              label="Aiming for"
              placeholder="e.g. 10-12% a year"
              error={e.expected_return}
              {...register('expected_return')}
            />
          </div>
        </fieldset>

        <fieldset className="grid gap-5">
          <legend className="mb-1 font-semibold">Price and dates</legend>
          <div className="grid gap-5 sm:grid-cols-2">
            <FormField
              label="List price (₹)"
              inputMode="decimal"
              autoComplete="off"
              error={e.list_price}
              {...register('list_price')}
            />
            <FormField
              label="Offer price (₹)"
              inputMode="decimal"
              autoComplete="off"
              hint="The same as the list price for no offer, 0 for free."
              error={e.price}
              {...register('price')}
            />
            <FormField
              label="On sale from"
              type="date"
              error={e.published_on}
              {...register('published_on')}
            />
            <FormField
              label="On sale until"
              type="date"
              hint="Buyers keep access afterwards."
              error={e.expires_on}
              {...register('expires_on')}
            />
          </div>
        </fieldset>

        <fieldset className="grid gap-5">
          <legend className="mb-1 font-semibold">Research, for buyers only</legend>
          <FormField
            label="Instrument"
            placeholder="e.g. Nifty 50 index fund, direct growth"
            error={e.instrument}
            {...register('instrument')}
          />
          <TextareaField
            label="Research notes"
            rows={6}
            error={e.research_notes}
            {...register('research_notes')}
          />
          <TextareaField
            label="Sources (optional)"
            hint={`One https:// address per line, up to ${MAX_LINKS}.`}
            rows={3}
            spellCheck={false}
            error={e.links}
            {...register('links')}
          />
        </fieldset>

        <CheckboxField
          label="Show in the shop"
          hint="Off hides the pick even between its sale dates."
          {...register('is_active')}
        />
        <FormActions
          pending={formState.isSubmitting}
          label={pick ? 'Save changes' : 'Add pick'}
          onCancel={cancel}
        />
      </form>
    </div>
  )
}
