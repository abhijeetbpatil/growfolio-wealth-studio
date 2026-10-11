import { LoaderCircle, Sparkles } from 'lucide-react'
import { useState, type FormEvent } from 'react'

import { FormField } from '@/components/shared/FormField'
import { TextareaField } from '@/components/shared/TextareaField'
import { Button } from '@/components/ui/button'
import { AiGate, Feedback } from '@/features/ai/components/AiAccess'
import { AiError, AiReview } from '@/features/ai/components/AiReview'
import { useDraftPost } from '@/features/ai/hooks/useAssist'
import type { PostDraftOut } from '@/features/ai/types'

export const BLOG_DRAFT = 'admin.blog.draft'

/** Writes a first draft from a topic. The draft fills the form below; nothing is saved until the
 *  editor saves the post. */
export function BlogDraftAssist({
  result,
  onDraft,
}: {
  result: PostDraftOut | null
  onDraft: (out: PostDraftOut) => void
}) {
  const [open, setOpen] = useState(false)
  const [topic, setTopic] = useState('')
  const [notes, setNotes] = useState('')
  const draft = useDraftPost()

  const submit = (e: FormEvent) => {
    e.preventDefault()
    draft.mutate({ topic: topic.trim(), notes: notes.trim() }, { onSuccess: onDraft })
  }

  return (
    <AiGate feature={BLOG_DRAFT} unit="draft">
      <div className="grid gap-4 rounded-lg border border-dashed p-4">
        {open ? (
          <form onSubmit={submit} className="grid gap-4">
            <FormField
              label="What’s the post about?"
              placeholder="e.g. Old vs new tax regime for salaried people"
              required
              minLength={5}
              maxLength={300}
              value={topic}
              onChange={(e) => setTopic(e.target.value)}
            />
            <TextareaField
              label="Points to cover (optional)"
              hint="Audience, angle, facts you want in it. Don’t include anyone’s personal details."
              rows={3}
              maxLength={4000}
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
            />
            <AiError error={draft.error} />
            <div className="flex flex-wrap gap-2">
              <Button type="submit" disabled={draft.isPending || topic.trim().length < 5}>
                {draft.isPending ? (
                  <LoaderCircle className="animate-spin motion-reduce:animate-none" aria-hidden />
                ) : (
                  <Sparkles aria-hidden />
                )}
                {result ? 'Write another draft' : 'Write a draft'}
              </Button>
              <Button type="button" variant="ghost" onClick={() => setOpen(false)}>
                Close
              </Button>
            </div>
          </form>
        ) : (
          <div className="flex flex-wrap items-center justify-between gap-3">
            <p className="text-sm text-muted-foreground">
              Start from an AI draft, then edit it. Compliance checks run on what it writes.
            </p>
            <Button type="button" variant="outline" size="sm" onClick={() => setOpen(true)}>
              <Sparkles aria-hidden />
              Draft with AI
            </Button>
          </div>
        )}
        {result ? (
          <div className="grid gap-3 border-t pt-4">
            <p className="text-sm text-muted-foreground">
              The draft is in the form below. These checks ran on the AI’s draft, not on your edits.
            </p>
            <AiReview findings={result.findings} claims={result.draft.claims_to_verify} />
            <Feedback key={result.usage_id} feature={BLOG_DRAFT} usageId={result.usage_id} />
          </div>
        ) : null}
      </div>
    </AiGate>
  )
}
