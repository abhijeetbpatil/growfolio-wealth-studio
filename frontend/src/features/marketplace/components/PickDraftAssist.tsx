import { LoaderCircle, Sparkles } from 'lucide-react'
import { useState, type FormEvent } from 'react'

import { FormField } from '@/components/shared/FormField'
import { TextareaField } from '@/components/shared/TextareaField'
import { Button } from '@/components/ui/button'
import { AiGate, Feedback } from '@/features/ai/components/AiAccess'
import { AiError, AiReview } from '@/features/ai/components/AiReview'
import { useDraftPick } from '@/features/ai/hooks/useAssist'
import type { PickDraftOut } from '@/features/ai/types'

import type { Kind } from '../types'

export const PICK_DRAFT = 'admin.pick.draft'

/** Turns an analyst's notes into a write-up that fills the form. Figures the notes don't contain
 *  are listed so they can be checked; nothing is saved until the pick is. */
export function PickDraftAssist({
  kind,
  result,
  onDraft,
}: {
  kind: Kind | undefined
  result: PickDraftOut | null
  onDraft: (out: PickDraftOut, instrument: string) => void
}) {
  const [open, setOpen] = useState(false)
  const [instrument, setInstrument] = useState('')
  const [notes, setNotes] = useState('')
  const draft = useDraftPick()
  const ready = kind && instrument.trim().length >= 2 && notes.trim().length >= 20

  const submit = (e: FormEvent) => {
    e.preventDefault()
    if (!kind) return
    draft.mutate(
      { kind, instrument: instrument.trim(), notes: notes.trim() },
      { onSuccess: (out, input) => onDraft(out, input.instrument) },
    )
  }

  return (
    <AiGate feature={PICK_DRAFT} unit="write-up">
      <div className="grid gap-4 rounded-lg border border-dashed p-4">
        {open ? (
          <form onSubmit={submit} className="grid gap-4">
            <FormField
              label="Instrument"
              placeholder="e.g. Nifty 50 index fund, direct growth"
              required
              minLength={2}
              maxLength={160}
              value={instrument}
              onChange={(e) => setInstrument(e.target.value)}
            />
            <TextareaField
              label="Your research notes"
              hint="The write-up uses only these, for the shelf chosen below. At least 20 characters."
              rows={6}
              required
              minLength={20}
              maxLength={6000}
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
            />
            <AiError error={draft.error} />
            <div className="flex flex-wrap gap-2">
              <Button type="submit" disabled={draft.isPending || !ready}>
                {draft.isPending ? (
                  <LoaderCircle className="animate-spin motion-reduce:animate-none" aria-hidden />
                ) : (
                  <Sparkles aria-hidden />
                )}
                {result ? 'Write it up again' : 'Write it up'}
              </Button>
              <Button type="button" variant="ghost" onClick={() => setOpen(false)}>
                Close
              </Button>
            </div>
          </form>
        ) : (
          <div className="flex flex-wrap items-center justify-between gap-3">
            <p className="text-sm text-muted-foreground">
              Paste your research notes and get a write-up to edit. Compliance checks run on it.
            </p>
            <Button type="button" variant="outline" size="sm" onClick={() => setOpen(true)}>
              <Sparkles aria-hidden />
              Write up with AI
            </Button>
          </div>
        )}
        {result ? (
          <div className="grid gap-3 border-t pt-4">
            <p className="text-sm text-muted-foreground">
              The write-up is in the form below. Set the prices, dates and target return yourself.
              These checks ran on the AI’s write-up, not on your edits.
            </p>
            <AiReview
              findings={result.findings}
              unverified={result.unverified}
              unverifiedNote="in your research notes"
              claims={result.draft.claims_to_verify}
            />
            <Feedback key={result.usage_id} feature={PICK_DRAFT} usageId={result.usage_id} />
          </div>
        ) : null}
      </div>
    </AiGate>
  )
}
