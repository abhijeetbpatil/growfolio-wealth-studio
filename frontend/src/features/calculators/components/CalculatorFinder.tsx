import { Link, useNavigate } from '@tanstack/react-router'
import { LoaderCircle, Sparkles } from 'lucide-react'
import { useState, type FormEvent } from 'react'

import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { AiGate, AiPrice, Feedback } from '@/features/ai/components/AiAccess'
import { AiError } from '@/features/ai/components/AiReview'
import { isAskShown, useAiFeature } from '@/features/ai/hooks/useAiAccess'
import { useRouteCalculator } from '@/features/ai/hooks/useAssist'
import type { RouteOut } from '@/features/ai/types'

const FEATURE = 'calculators.route'

/** "What do you want to work out?": picks the calculator and fills in the values the question (or the
 *  person's profile) states. Nothing runs until they open it. Hidden when AI is off. */
export function CalculatorFinder() {
  const { feature, balance } = useAiFeature(FEATURE)
  const [question, setQuestion] = useState('')
  const route = useRouteCalculator()
  if (!isAskShown(feature)) return null

  const submit = (e: FormEvent) => {
    e.preventDefault()
    route.mutate({ question: question.trim() })
  }

  return (
    <section
      aria-labelledby="calc-finder"
      className="grid gap-3 rounded-lg border border-dashed p-5"
    >
      <h2 id="calc-finder" className="flex items-center gap-2 font-semibold">
        <Sparkles className="size-4 text-primary" aria-hidden />
        What do you want to work out?
      </h2>
      <AiGate feature={FEATURE} unit="suggestion">
        <form onSubmit={submit} className="flex flex-col gap-2 sm:flex-row">
          <Input
            aria-label="Your question"
            placeholder="e.g. What would the EMI be on a ₹60 lakh home loan?"
            minLength={3}
            maxLength={500}
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
          />
          <Button type="submit" disabled={route.isPending || question.trim().length < 3}>
            {route.isPending ? (
              <LoaderCircle className="animate-spin motion-reduce:animate-none" aria-hidden />
            ) : null}
            Find
          </Button>
        </form>
        <AiPrice feature={feature} balance={balance} unit="suggestion" />
        <AiError error={route.error} />
        {route.data ? <Suggestion out={route.data} /> : null}
      </AiGate>
    </section>
  )
}

function Suggestion({ out }: { out: RouteOut }) {
  const navigate = useNavigate()
  const filled = Object.keys(out.inputs).length
  return (
    <div aria-live="polite" className="grid gap-3">
      {out.calculator ? (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-md bg-muted/60 p-4">
          <div className="grid gap-0.5">
            <p className="font-semibold">{out.calculator.name}</p>
            <p className="text-sm text-muted-foreground">{out.reason}</p>
            <p className="text-sm text-muted-foreground">
              {filled
                ? `${filled === 1 ? 'One value' : `${filled} values`} from your question filled in; the rest are the usual defaults.`
                : 'Opens with the usual defaults.'}
            </p>
          </div>
          <Button
            onClick={() =>
              // History state, not the URL: the values are the person's own and stay out of links and logs.
              void navigate({
                to: '/calculators/$key',
                params: { key: out.calculator!.key },
                state: { prefill: out.inputs },
              })
            }
          >
            Open calculator
          </Button>
        </div>
      ) : (
        <p className="font-medium">{out.clarify}</p>
      )}
      {out.dropped.length ? (
        <div className="text-sm">
          <p className="font-medium">Left for you to fill in</p>
          <ul className="num list-disc pl-5 text-muted-foreground">
            {out.dropped.map((d) => (
              <li key={d}>{d}</li>
            ))}
          </ul>
        </div>
      ) : null}
      {out.alternatives.length ? (
        <p className="text-sm text-muted-foreground">
          Also worth a look:{' '}
          {out.alternatives.map((a, i) => (
            <span key={a.key}>
              {i ? ', ' : ''}
              <Link
                to="/calculators/$key"
                params={{ key: a.key }}
                className="font-medium text-primary underline-offset-4 hover:underline"
              >
                {a.name}
              </Link>
            </span>
          ))}
        </p>
      ) : null}
      <Feedback feature={FEATURE} usageId={out.usage_id} />
    </div>
  )
}
