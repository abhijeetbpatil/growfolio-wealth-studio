import { Lock, Sparkles } from 'lucide-react'
import { useId } from 'react'

import { Button } from '@/components/ui/button'
import { formatMoney } from '@/lib/format'

import { useAiFeature, useExposed } from '../hooks/useAiAccess'
import { useExplain } from '../hooks/useExplain'
import type { Driver, Explanation, Subject } from '../types'

import { AiLocked, AiPrice, Feedback } from './AiAccess'
import { AiError, AiReview } from './AiReview'

// Explaining is a nice-to-have on each page: when AI is off here, or this feature isn't theirs,
// the button just isn't there. Limits that the person can do something about are shown.
const HIDDEN = new Set(['ai_off', 'feature_off', 'no_permission'])

const dateFmt = new Intl.DateTimeFormat('en-IN', {
  day: 'numeric',
  month: 'short',
  year: 'numeric',
  timeZone: 'UTC',
})
const numFmt = new Intl.NumberFormat('en-IN', { maximumFractionDigits: 2 })

/** A driver as words: signs are spelt out ("Down ₹20,000", "Minus 3%") so they never rest on colour
 *  or a hyphen that's easy to miss. */
function driverValue(d: Driver): string {
  const v = String(d.value)
  const n = Number(v)
  if (d.kind === 'date' && !Number.isNaN(Date.parse(v))) return dateFmt.format(new Date(v))
  if (d.kind === 'text' || d.kind === 'date' || !Number.isFinite(n)) return v
  const abs =
    d.kind === 'inr'
      ? formatMoney(Math.abs(n))
      : d.kind === 'pct'
        ? `${numFmt.format(Math.abs(n))}%`
        : d.kind === 'years' || d.kind === 'months'
          ? `${numFmt.format(Math.abs(n))} ${d.kind}`
          : numFmt.format(Math.abs(n))
  if (d.label.startsWith('Change')) return n === 0 ? 'No change' : `${n > 0 ? 'Up' : 'Down'} ${abs}`
  return n < 0 ? `Minus ${abs}` : abs
}

/** "Explain this" for a result on the page. The server recomputes the figures from what it holds
 *  (nothing on screen is trusted), and the model only puts them into words. */
export function ExplainPanel({ subject, what }: { subject: Subject; what: string }) {
  const key = `explain.${subject.kind}`
  const { feature, balance } = useAiFeature(key)
  const shown = feature !== undefined && !HIDDEN.has(feature.reason ?? '')
  useExposed(key, shown)
  const run = useExplain()
  // A calculator's inputs can change after it was explained; an old answer isn't shown for new inputs.
  const current =
    run.data && JSON.stringify(run.variables) === JSON.stringify(subject) ? run.data : undefined

  if (!shown) return null
  if (current) return <ExplanationView result={current} feature={key} />
  if (!feature.allowed) {
    return feature.reason === 'top_up' ? (
      <AiLocked feature={feature} balance={balance} unit="explanation" />
    ) : (
      <p className="flex items-center gap-2 text-sm text-muted-foreground">
        <Lock className="size-4 shrink-0" aria-hidden />
        {feature.message}
      </p>
    )
  }
  return (
    <div className="grid gap-2">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
        <Button
          variant="outline"
          className="w-fit"
          disabled={run.isPending}
          onClick={() => run.mutate(subject)}
        >
          <Sparkles aria-hidden />
          {run.isPending ? 'Explaining…' : run.data ? `Explain ${what} again` : `Explain ${what}`}
        </Button>
        <AiPrice feature={feature} balance={balance} unit="explanation" />
      </div>
      <AiError error={run.error} />
    </div>
  )
}

export function ExplanationView({ result, feature }: { result: Explanation; feature: string }) {
  const id = useId()
  return (
    <section
      aria-labelledby={id}
      className="grid max-w-3xl gap-5 rounded-lg border bg-card p-5 sm:p-6"
    >
      <div className="grid gap-2">
        <h2 id={id} className="flex items-center gap-2 font-semibold">
          <Sparkles className="size-4 text-primary" aria-hidden />
          {result.title}
        </h2>
        <p>{result.summary}</p>
      </div>

      {result.steps.length > 0 ? (
        <div className="grid gap-2">
          <h3 className="text-sm font-medium">How it comes about</h3>
          <ol className="grid list-decimal gap-1.5 pl-5 text-sm">
            {result.steps.map((s) => (
              <li key={s}>{s}</li>
            ))}
          </ol>
        </div>
      ) : null}

      <div className="grid gap-2">
        <h3 className="text-sm font-medium">The figures, worked out from your data</h3>
        <dl className="grid gap-x-6 gap-y-1.5 text-sm sm:grid-cols-[minmax(0,1fr)_auto]">
          {result.drivers.map((d) => (
            <div key={d.label} className="contents">
              <dt className="text-muted-foreground">{d.label}</dt>
              <dd className="num font-medium sm:text-right">{driverValue(d)}</dd>
            </div>
          ))}
        </dl>
      </div>

      {result.caveats.length > 0 ? (
        <ul className="grid list-disc gap-1 pl-5 text-sm text-muted-foreground">
          {result.caveats.map((c) => (
            <li key={c}>{c}</li>
          ))}
        </ul>
      ) : null}

      {result.unverified.length > 0 ? (
        <AiReview unverified={result.unverified} unverifiedNote="among the figures above" />
      ) : null}

      <div className="flex flex-wrap items-center justify-between gap-2">
        {result.usage_id ? <Feedback feature={feature} usageId={result.usage_id} /> : <span />}
        {result.cached ? (
          <span className="text-xs text-muted-foreground">
            Your figures haven’t changed, so this is the earlier explanation, at no charge.
          </span>
        ) : null}
      </div>
      <p className="text-xs text-muted-foreground">{result.disclaimer}</p>
    </section>
  )
}
