import { useQuery } from '@tanstack/react-query'
import { LoaderCircle, Sparkles, X } from 'lucide-react'

import { Button } from '@/components/ui/button'
import { AiGate, AiPrice, Feedback } from '@/features/ai/components/AiAccess'
import { AiError, AiReview } from '@/features/ai/components/AiReview'
import { useAiFeature } from '@/features/ai/hooks/useAiAccess'
import { useSuggestFaqs } from '@/features/ai/hooks/useAssist'
import type { FaqSuggestion } from '@/features/ai/types'
import { formatDate } from '@/features/wealth/format'

import { helpQuestionsQuery, useClearHelpQuestions } from '../hooks/useContent'

export const FAQ_SUGGEST = 'admin.faq.suggest'

/** Questions the help bot couldn't answer, stored without who asked. An admin clears them, or turns
 *  them into FAQs, by hand or from AI suggestions. */
export function UnansweredQuestions({
  tenant,
  onUse,
}: {
  tenant?: string
  onUse: (s: FaqSuggestion) => void
}) {
  const { data, isError } = useQuery(helpQuestionsQuery(tenant))
  const clear = useClearHelpQuestions()
  const { feature, balance } = useAiFeature(FAQ_SUGGEST)
  const suggest = useSuggestFaqs()
  const open = new Set(data?.map((q) => q.id))
  // A suggestion goes once an FAQ (or a clear) has resolved every question it came from.
  const suggestions = suggest.data?.suggestions.filter((s) =>
    s.question_ids.some((id) => open.has(id)),
  )

  return (
    <section aria-labelledby="unanswered" className="grid gap-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h2 id="unanswered" className="text-xl font-semibold">
            Unanswered questions
          </h2>
          <p className="mt-1 text-sm text-muted-foreground">
            What people asked the help bot that these pages don’t cover. Names aren’t kept.
          </p>
        </div>
        {data?.length ? (
          <AiGate feature={FAQ_SUGGEST} unit="set of suggestions">
            <div className="grid justify-items-end gap-1">
              <Button
                variant="outline"
                disabled={suggest.isPending}
                onClick={() => suggest.mutate(tenant)}
              >
                {suggest.isPending ? (
                  <LoaderCircle className="animate-spin motion-reduce:animate-none" aria-hidden />
                ) : (
                  <Sparkles aria-hidden />
                )}
                Suggest FAQs
              </Button>
              {feature ? (
                <AiPrice feature={feature} balance={balance} unit="set of suggestions" />
              ) : null}
            </div>
          </AiGate>
        ) : null}
      </div>

      <AiError error={suggest.error} />
      {suggest.data ? (
        <div className="grid gap-3" aria-live="polite">
          {suggestions?.length ? (
            suggestions.map((s) => (
              <Suggestion key={s.question_ids.join()} suggestion={s} onUse={() => onUse(s)} />
            ))
          ) : (
            <p className="text-sm text-muted-foreground">No suggestions left to review.</p>
          )}
          <Feedback
            key={suggest.data.usage_id}
            feature={FAQ_SUGGEST}
            usageId={suggest.data.usage_id}
          />
        </div>
      ) : null}

      {isError ? (
        <p className="text-sm text-destructive">
          Couldn’t load the questions. Refresh the page to try again.
        </p>
      ) : !data ? null : data.length === 0 ? (
        <p className="text-sm text-muted-foreground">
          Nothing waiting. The help pages covered everything asked.
        </p>
      ) : (
        <ul className="divide-y rounded-lg border bg-card text-sm">
          {data.map((q) => (
            <li key={q.id} className="flex items-center justify-between gap-3 px-4 py-2.5">
              <span>{q.question}</span>
              <span className="flex shrink-0 items-center gap-2 text-muted-foreground">
                <span className="num">{formatDate(q.created_at.slice(0, 10))}</span>
                <Button
                  variant="ghost"
                  size="icon"
                  aria-label={`Clear “${q.question}”`}
                  disabled={clear.isPending}
                  onClick={() => clear.mutate({ tenant, ids: [q.id] })}
                >
                  <X aria-hidden />
                </Button>
              </span>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}

function Suggestion({ suggestion: s, onUse }: { suggestion: FaqSuggestion; onUse: () => void }) {
  return (
    <article className="grid gap-3 rounded-lg border border-dashed p-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="grid gap-1">
          <h3 className="font-semibold">{s.question}</h3>
          <p className="text-sm whitespace-pre-line text-muted-foreground">{s.answer}</p>
        </div>
        <Button size="sm" onClick={onUse}>
          Use this
        </Button>
      </div>
      <div className="text-sm">
        <p className="font-medium">
          {s.question_ids.length === 1 ? (
            'Asked once'
          ) : (
            <>
              Asked <span className="num">{s.question_ids.length}</span> times, for example
            </>
          )}
        </p>
        <ul className="list-disc pl-5 text-muted-foreground">
          {s.examples.map((e) => (
            <li key={e}>{e}</li>
          ))}
        </ul>
      </div>
      <AiReview findings={s.findings} claims={s.claims_to_verify} />
    </article>
  )
}
