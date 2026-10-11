import { zodResolver } from '@hookform/resolvers/zod'
import { lazy, Suspense, useState } from 'react'
import { useForm, useWatch } from 'react-hook-form'
import { z } from 'zod'

import { CheckboxField } from '@/components/shared/CheckboxField'
import { FormError } from '@/components/shared/FormError'
import { FormField } from '@/components/shared/FormField'
import { TextareaField } from '@/components/shared/TextareaField'
import { Button } from '@/components/ui/button'
import { recordAiEvent } from '@/features/ai/hooks/useAiAccess'
import type { PostDraftOut } from '@/features/ai/types'
import { FormActions } from '@/features/wealth/components/EntitySheet'
import { orNull } from '@/features/wealth/forms'
import { applyServerErrors } from '@/lib/errors'

import { useSavePost } from '../hooks/useContent'
import type { PostAdmin } from '../types'

import { BLOG_DRAFT, BlogDraftAssist } from './BlogDraftAssist'

const Markdown = lazy(() => import('./Markdown'))

const MAX_TAGS = 8
const TAG = /^[a-z0-9][a-z0-9 -]{0,29}$/

// Mirrors the API's rules so most mistakes show before a round trip.
const schema = z.object({
  title: z.string().trim().min(3, 'At least 3 characters').max(200),
  slug: z
    .string()
    .trim()
    .max(120)
    .regex(/^([a-z0-9]+(-[a-z0-9]+)*)?$/, 'Lowercase letters, numbers and single hyphens'),
  summary: z.string().trim().min(10, 'At least 10 characters').max(500),
  body: z.string().trim().min(1, 'Write the post').max(50_000),
  cover_image_url: z.union([
    z.literal(''),
    z.url({ protocol: /^https$/, message: 'Use an https:// image address' }).max(500),
  ]),
  tags: z
    .string()
    .transform((s) => [
      ...new Set(
        s
          .split(',')
          .map((t) => t.trim().toLowerCase())
          .filter(Boolean),
      ),
    ])
    .refine((list) => list.length <= MAX_TAGS, `Up to ${MAX_TAGS} topics`)
    .refine(
      (list) => list.every((t) => TAG.test(t)),
      'Topics use letters, numbers, spaces and hyphens, up to 30 characters',
    ),
  author_name: z.string().trim().min(2, 'At least 2 characters').max(100),
  is_featured: z.boolean(),
  is_published: z.boolean(),
})
type Values = z.input<typeof schema>
const FIELDS = Object.keys(schema.shape) as (keyof Values)[]

type Props = { post?: PostAdmin; tenant?: string; author: string; onDone: () => void }

export function PostForm({ post, tenant, author, onDone }: Props) {
  const save = useSavePost()
  const [formError, setFormError] = useState<string | null>(null)
  const [preview, setPreview] = useState(false)
  const [drafted, setDrafted] = useState<PostDraftOut | null>(null)
  const { register, handleSubmit, setError, setValue, getValues, formState, control } = useForm<
    Values,
    unknown,
    z.output<typeof schema>
  >({
    resolver: zodResolver(schema),
    defaultValues: {
      title: post?.title ?? '',
      slug: post?.slug ?? '',
      summary: post?.summary ?? '',
      body: post?.body ?? '',
      cover_image_url: post?.cover_image_url ?? '',
      tags: (post?.tags ?? []).join(', '),
      author_name: post?.author_name ?? author,
      is_featured: post?.is_featured ?? false,
      is_published: post?.is_published ?? false,
    },
  })
  const body = useWatch({ control, name: 'body' })
  const e = formState.errors

  const onSubmit = handleSubmit(async ({ slug, cover_image_url, ...v }) => {
    setFormError(null)
    // A blank slug on create lets the API make one from the title; on edit it keeps the old one.
    const fields = { ...v, cover_image_url: orNull(cover_image_url) }
    try {
      await save.mutateAsync(
        post
          ? { id: post.id, body: { ...fields, ...(slug ? { slug } : {}) } }
          : { id: null, tenant, body: { ...fields, slug: orNull(slug) } },
      )
      if (drafted) {
        const d = drafted.draft
        const kept =
          v.title === d.title.trim() && v.summary === d.summary.trim() && v.body === d.body.trim()
        void recordAiEvent(BLOG_DRAFT, kept ? 'accepted' : 'edited', drafted.usage_id)
      }
      onDone()
    } catch (err) {
      setFormError(applyServerErrors(err, setError, FIELDS))
    }
  })

  const applyDraft = (out: PostDraftOut) => {
    if (
      getValues('body').trim() &&
      !window.confirm('Replace what you’ve written with the AI draft?')
    )
      return
    const d = out.draft
    const opts = { shouldDirty: true, shouldValidate: formState.isSubmitted }
    setValue('title', d.title, opts)
    setValue('summary', d.summary, opts)
    setValue('body', d.body, opts)
    setValue('tags', d.tags.join(', '), opts)
    setPreview(false)
    setDrafted(out)
  }
  const cancel = () => {
    if (drafted) void recordAiEvent(BLOG_DRAFT, 'rejected', drafted.usage_id)
    onDone()
  }

  return (
    <div className="grid gap-6">
      {post ? null : <BlogDraftAssist result={drafted} onDraft={applyDraft} />}
      <form onSubmit={onSubmit} noValidate className="grid gap-5">
        <FormError message={formError} />
        <FormField label="Title" error={e.title} {...register('title')} />
        <FormField
          label="Web address"
          hint={
            post
              ? 'Changing it breaks links people have already shared.'
              : 'Leave blank to make one from the title.'
          }
          autoComplete="off"
          spellCheck={false}
          error={e.slug}
          {...register('slug')}
        />
        <TextareaField
          label="Summary"
          hint="Shown on the blog list. One or two sentences."
          rows={2}
          error={e.summary}
          {...register('summary')}
        />

        <div className="grid gap-2">
          <div className="flex items-center justify-between gap-3">
            <span className="text-sm text-muted-foreground">
              Markdown: ## headings, **bold**, [links](https://…), lists. HTML is not shown.
            </span>
            <Button
              type="button"
              variant="outline"
              size="sm"
              aria-pressed={preview}
              onClick={() => setPreview((p) => !p)}
            >
              {preview ? 'Back to writing' : 'Preview'}
            </Button>
          </div>
          {preview ? (
            <div className="max-h-[32rem] overflow-y-auto rounded-md border bg-background p-4">
              <Suspense fallback={<p className="text-muted-foreground">Loading preview…</p>}>
                {body.trim() ? (
                  <Markdown>{body}</Markdown>
                ) : (
                  <p className="text-muted-foreground">Nothing to preview yet.</p>
                )}
              </Suspense>
            </div>
          ) : (
            <TextareaField
              label="Post"
              rows={16}
              className="w-full rounded-md border border-input bg-card px-3 py-2 font-mono text-sm shadow-xs outline-none focus-visible:border-ring focus-visible:ring-[3px] focus-visible:ring-ring/50 aria-invalid:border-destructive"
              error={e.body}
              {...register('body')}
            />
          )}
          {preview && e.body ? <p className="text-sm text-destructive">{e.body.message}</p> : null}
        </div>

        <FormField
          label="Cover image address (optional)"
          type="url"
          placeholder="https://"
          error={e.cover_image_url}
          {...register('cover_image_url')}
        />
        <div className="grid gap-5 sm:grid-cols-2">
          <FormField
            label="Topics (optional)"
            hint="Separate with commas, e.g. sip, tax"
            autoComplete="off"
            error={e.tags}
            {...register('tags')}
          />
          <FormField label="Author" error={e.author_name} {...register('author_name')} />
        </div>
        <CheckboxField label="Feature at the top of the blog" {...register('is_featured')} />
        <CheckboxField label="Published, so readers can see it" {...register('is_published')} />
        <FormActions
          pending={formState.isSubmitting}
          label={post ? 'Save changes' : 'Add post'}
          onCancel={cancel}
        />
      </form>
    </div>
  )
}
