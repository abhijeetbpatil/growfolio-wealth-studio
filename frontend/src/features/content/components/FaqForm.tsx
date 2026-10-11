import { zodResolver } from '@hookform/resolvers/zod'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { z } from 'zod'

import { CheckboxField } from '@/components/shared/CheckboxField'
import { FormError } from '@/components/shared/FormError'
import { FormField } from '@/components/shared/FormField'
import { TextareaField } from '@/components/shared/TextareaField'
import { FormActions } from '@/features/wealth/components/EntitySheet'
import { orNull, str } from '@/features/wealth/forms'
import type { FaqSuggestion } from '@/features/ai/types'
import { applyServerErrors } from '@/lib/errors'

import { useSaveFaq } from '../hooks/useContent'
import type { Faq } from '../types'

const schema = z.object({
  question: z.string().trim().min(5, 'At least 5 characters').max(300),
  answer: z.string().trim().min(1, 'Write an answer').max(5000),
  category: z.string().trim().max(60),
  position: z
    .string()
    .trim()
    .regex(/^\d{1,4}$/, 'Enter a whole number from 0 to 9999'),
  is_active: z.boolean(),
})
type Values = z.input<typeof schema>
const FIELDS = Object.keys(schema.shape) as (keyof Values)[]

type Props = {
  faq?: Faq
  /** An AI suggestion to start a new question from. It starts hidden, so an editor checks it first. */
  suggestion?: FaqSuggestion
  tenant?: string
  /** Existing categories, offered as suggestions so spellings stay consistent. */
  categories: string[]
  onDone: () => void
}

export function FaqForm({ faq, suggestion, tenant, categories, onDone }: Props) {
  const save = useSaveFaq()
  const [formError, setFormError] = useState<string | null>(null)
  const { register, handleSubmit, setError, formState } = useForm<
    Values,
    unknown,
    z.output<typeof schema>
  >({
    resolver: zodResolver(schema),
    defaultValues: {
      question: faq?.question ?? suggestion?.question ?? '',
      answer: faq?.answer ?? suggestion?.answer ?? '',
      category: faq?.category ?? suggestion?.category ?? '',
      position: str(faq?.position ?? 0),
      is_active: faq?.is_active ?? !suggestion,
    },
  })
  const e = formState.errors

  const onSubmit = handleSubmit(async (v) => {
    setFormError(null)
    // A blank category goes as null, which also clears it on edit.
    const body = { ...v, category: orNull(v.category), position: Number(v.position) }
    try {
      await save.mutateAsync(
        faq
          ? { id: faq.id, body }
          : // Saving clears the unanswered questions this one answers.
            { id: null, tenant, body: { ...body, resolves: suggestion?.question_ids } },
      )
      onDone()
    } catch (err) {
      setFormError(applyServerErrors(err, setError, FIELDS))
    }
  })

  return (
    <form onSubmit={onSubmit} noValidate className="grid gap-5">
      <FormError message={formError} />
      <FormField label="Question" error={e.question} {...register('question')} />
      <TextareaField
        label="Answer"
        hint="Plain text. Line breaks are kept."
        rows={6}
        error={e.answer}
        {...register('answer')}
      />
      <div className="grid gap-5 sm:grid-cols-[1fr_8rem]">
        <FormField
          label="Section (optional)"
          hint="Questions with the same section are grouped on the Help page."
          list="faq-categories"
          autoComplete="off"
          error={e.category}
          {...register('category')}
        />
        <FormField
          label="Order"
          inputMode="numeric"
          hint="Lower comes first."
          error={e.position}
          {...register('position')}
        />
      </div>
      <datalist id="faq-categories">
        {categories.map((c) => (
          <option key={c} value={c} />
        ))}
      </datalist>
      <CheckboxField label="Shown on the Help page" {...register('is_active')} />
      <FormActions
        pending={formState.isSubmitting}
        label={faq ? 'Save changes' : 'Add question'}
        onCancel={onDone}
      />
    </form>
  )
}
