import { Link } from '@tanstack/react-router'
import { FileText, LoaderCircle, MessageCircleQuestion } from 'lucide-react'
import { useState, type FormEvent } from 'react'

import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { AiGate, Feedback } from '@/features/ai/components/AiAccess'
import { AiError, AiReview } from '@/features/ai/components/AiReview'
import { isAskShown, useAiFeature } from '@/features/ai/hooks/useAiAccess'
import { useAskHelp } from '@/features/ai/hooks/useAssist'
import type { HelpAnswer } from '@/features/ai/types'

const FEATURE = 'help.answer'

/** The help bot: answers from this page's FAQs and the blog, and links to what it used. Free. Hidden
 *  when AI is off; the search below still works. */
export function HelpAsk() {
  const { feature } = useAiFeature(FEATURE)
  const [question, setQuestion] = useState('')
  const ask = useAskHelp()
  if (!isAskShown(feature)) return null

  const submit = (e: FormEvent) => {
    e.preventDefault()
    ask.mutate({ question: question.trim() })
  }

  return (
    <section aria-labelledby="help-ask" className="grid gap-4 rounded-lg border bg-card p-5">
      <div className="grid gap-1">
        <h2 id="help-ask" className="flex items-center gap-2 text-lg font-semibold">
          <MessageCircleQuestion className="size-5 text-primary" aria-hidden />
          Ask a question
        </h2>
        <p className="text-sm text-muted-foreground">
          Answered from our help pages and articles, with links to them. Free.
        </p>
      </div>
      <AiGate feature={FEATURE} unit="answer">
        <form onSubmit={submit} className="flex flex-col gap-2 sm:flex-row">
          <Input
            aria-label="Your question"
            placeholder="e.g. How do I add money to my wallet?"
            minLength={3}
            maxLength={500}
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
          />
          <Button type="submit" disabled={ask.isPending || question.trim().length < 3}>
            {ask.isPending ? (
              <LoaderCircle className="animate-spin motion-reduce:animate-none" aria-hidden />
            ) : null}
            Ask
          </Button>
        </form>
        <AiError error={ask.error} />
        {ask.data ? <Answer answer={ask.data} /> : null}
      </AiGate>
    </section>
  )
}

function Answer({ answer: a }: { answer: HelpAnswer }) {
  if (!a.answered)
    return (
      <div aria-live="polite" className="grid gap-1 text-sm">
        <p className="font-medium">The help pages don’t cover that yet.</p>
        <p className="text-muted-foreground">
          We’ve passed the question on to the team, without your name, so they can add an answer.
          Try other words, or{' '}
          <Link
            to="/copilot"
            className="font-medium text-primary underline-offset-4 hover:underline"
          >
            ask Growfolio
          </Link>{' '}
          about your own figures.
        </p>
      </div>
    )
  return (
    <div aria-live="polite" className="grid gap-3">
      <p className="num whitespace-pre-line">{a.answer}</p>
      <div className="grid gap-1.5">
        <p className="text-sm font-medium">From</p>
        <ul className="grid gap-1.5 text-sm">
          {a.sources.map((s) => (
            <li key={s.id} className="flex gap-2">
              <FileText className="mt-0.5 size-4 shrink-0 text-muted-foreground" aria-hidden />
              {s.kind === 'post' && s.slug ? (
                <Link
                  to="/blog/$slug"
                  params={{ slug: s.slug }}
                  className="font-medium text-primary underline-offset-4 hover:underline"
                >
                  {s.title}
                </Link>
              ) : (
                <span>
                  <span className="font-medium">{s.title}</span>{' '}
                  <span className="text-muted-foreground">(a question on this page)</span>
                </span>
              )}
            </li>
          ))}
        </ul>
      </div>
      {a.unverified.length ? (
        <AiReview unverified={a.unverified} unverifiedNote="in the pages it links to" />
      ) : null}
      {a.usage_id ? <Feedback feature={FEATURE} usageId={a.usage_id} /> : null}
      <p className="text-xs text-muted-foreground">{a.disclaimer}</p>
    </div>
  )
}
