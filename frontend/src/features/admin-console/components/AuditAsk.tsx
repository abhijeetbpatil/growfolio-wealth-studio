import { LoaderCircle, Sparkles } from 'lucide-react'
import { useState, type FormEvent } from 'react'

import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { AiGate, Feedback } from '@/features/ai/components/AiAccess'
import { AiError, AiReview } from '@/features/ai/components/AiReview'
import { useSearchAudit } from '@/features/ai/hooks/useAssist'
import type { AuditSearchOut } from '@/features/ai/types'

const FEATURE = 'admin.audit.search'

/** Turns a plain question into the filters below. The AI never sees log entries, only the list of
 *  event names; the filters it picks are applied like any other. */
export function AuditAsk({ onFilters }: { onFilters: (f: AuditSearchOut['filters']) => void }) {
  const [question, setQuestion] = useState('')
  const [result, setResult] = useState<AuditSearchOut | null>(null)
  const search = useSearchAudit()

  const submit = (e: FormEvent) => {
    e.preventDefault()
    search.mutate(
      { question: question.trim() },
      {
        onSuccess: (out) => {
          setResult(out)
          onFilters(out.filters)
        },
      },
    )
  }

  return (
    <AiGate feature={FEATURE} unit="search">
      <div className="grid gap-3 rounded-lg border border-dashed p-4">
        <form onSubmit={submit} className="flex flex-wrap items-end gap-3">
          <div className="grid min-w-64 flex-1 gap-1.5">
            <label htmlFor="audit-ask" className="text-sm font-medium">
              Ask in plain words
            </label>
            <Input
              id="audit-ask"
              placeholder="e.g. role changes last month"
              minLength={3}
              maxLength={500}
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
            />
          </div>
          <Button type="submit" disabled={search.isPending || question.trim().length < 3}>
            {search.isPending ? (
              <LoaderCircle className="animate-spin motion-reduce:animate-none" aria-hidden />
            ) : (
              <Sparkles aria-hidden />
            )}
            Set filters
          </Button>
        </form>
        <AiError error={search.error} />
        {result ? (
          <div className="grid gap-2 text-sm" aria-live="polite">
            <p>
              {result.explanation}{' '}
              <span className="text-muted-foreground">
                Filters below are set; change any of them.
              </span>
            </p>
            {result.dropped.length ? <AiReview dropped={result.dropped} /> : null}
            <Feedback key={result.usage_id} feature={FEATURE} usageId={result.usage_id} />
          </div>
        ) : null}
      </div>
    </AiGate>
  )
}
