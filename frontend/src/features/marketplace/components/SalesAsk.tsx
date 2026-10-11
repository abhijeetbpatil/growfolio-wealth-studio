import { LoaderCircle, Sparkles } from 'lucide-react'
import { useState, type FormEvent } from 'react'

import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { AiGate, Feedback } from '@/features/ai/components/AiAccess'
import { AiError, AiReview } from '@/features/ai/components/AiReview'
import { useAskSales } from '@/features/ai/hooks/useAssist'

const FEATURE = 'admin.sales.ask'

/** Questions about sales, answered from the same report this page shows. The AI sees totals per
 *  day and per pick, never customers. */
export function SalesAsk() {
  const [question, setQuestion] = useState('')
  const ask = useAskSales()
  const result = ask.data

  const send = (q: string) => {
    setQuestion(q)
    ask.mutate({ question: q.trim() })
  }
  const submit = (e: FormEvent) => {
    e.preventDefault()
    send(question)
  }

  return (
    <AiGate feature={FEATURE} unit="answer">
      <section
        aria-labelledby="sales-ask"
        className="grid gap-3 rounded-lg border border-dashed p-4"
      >
        <h2 id="sales-ask" className="font-semibold">
          Ask about sales
        </h2>
        <form onSubmit={submit} className="flex flex-wrap items-end gap-3">
          <div className="grid min-w-64 flex-1 gap-1.5">
            <label htmlFor="sales-question" className="text-sm text-muted-foreground">
              Covers every sale you can see. Say which dates you mean.
            </label>
            <Input
              id="sales-question"
              placeholder="e.g. How did September compare with August?"
              minLength={3}
              maxLength={500}
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
            />
          </div>
          <Button type="submit" disabled={ask.isPending || question.trim().length < 3}>
            {ask.isPending ? (
              <LoaderCircle className="animate-spin motion-reduce:animate-none" aria-hidden />
            ) : (
              <Sparkles aria-hidden />
            )}
            Ask
          </Button>
        </form>
        <AiError error={ask.error} />
        {result ? (
          <div className="grid gap-3" aria-live="polite">
            <p className="max-w-prose leading-relaxed whitespace-pre-line">{result.answer}</p>
            {result.unverified.length ? (
              <AiReview
                unverified={result.unverified}
                unverifiedNote="in the sales figures it looked at"
              />
            ) : null}
            {result.follow_ups.length ? (
              <div className="flex flex-wrap gap-2">
                {result.follow_ups.map((f) => (
                  <Button
                    key={f}
                    type="button"
                    variant="outline"
                    size="sm"
                    disabled={ask.isPending}
                    onClick={() => send(f)}
                  >
                    {f}
                  </Button>
                ))}
              </div>
            ) : null}
            <Feedback key={result.usage_id} feature={FEATURE} usageId={result.usage_id} />
          </div>
        ) : null}
      </section>
    </AiGate>
  )
}
