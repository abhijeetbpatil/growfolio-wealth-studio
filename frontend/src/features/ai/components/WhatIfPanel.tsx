import { LoaderCircle, Split } from 'lucide-react'
import { useId, useState, type FormEvent } from 'react'

import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'

import { isAskShown, useAiFeature, useExposed } from '../hooks/useAiAccess'
import { useWhatIf } from '../hooks/useAssist'
import { driverValue } from '../format'
import type { Driver, Figure, Subject, WhatIfOut } from '../types'

import { AiGate, AiPrice, Feedback } from './AiAccess'
import { AiError } from './AiReview'
import { ProposalCard } from './ProposalCard'

type Change = WhatIfOut['variants'][number]['changes'][number]

/** A figure's move against today, in words ("Down ₹1,20,000"), so it never rests on colour. */
function moved(f: Figure): string | null {
  if (f.change === null || f.change === undefined) return null
  return driverValue({ label: 'Change', value: f.change, kind: f.kind })
}

function fieldValue(c: Change, value: unknown): string {
  if (value === null || value === undefined) return '—'
  if (typeof value === 'boolean') return value ? 'Yes' : 'No'
  const kind = (c.kind === 'choice' ? 'text' : c.kind) as Driver['kind']
  return driverValue({ label: c.label, value: String(value), kind })
}

/** "What if…": the person asks in words, the server works out each scenario with the page's own maths
 *  and shows it beside today's figures. Nothing changes until they confirm a suggestion. The manual
 *  inputs on the page stay the way to try things without AI; this is hidden when AI is off. */
export function WhatIfPanel({ subject, example }: { subject: Subject; example: string }) {
  const key = `whatif.${subject.kind}`
  const { feature, balance } = useAiFeature(key)
  const [open, setOpen] = useState(false)
  const [question, setQuestion] = useState('')
  const run = useWhatIf()
  const id = useId()
  useExposed(key, isAskShown(feature))
  if (!isAskShown(feature)) return null
  // A calculator's inputs can change after a comparison; an old one isn't shown for new inputs.
  const current =
    run.data && JSON.stringify(run.variables.subject) === JSON.stringify(subject)
      ? run.data
      : undefined

  if (!open) {
    return (
      <Button variant="outline" className="w-fit" onClick={() => setOpen(true)}>
        <Split aria-hidden />
        Try a what-if
      </Button>
    )
  }

  const submit = (e: FormEvent) => {
    e.preventDefault()
    run.mutate({ subject, question: question.trim() })
  }

  return (
    <section
      aria-labelledby={id}
      className="grid max-w-3xl gap-3 rounded-lg border border-dashed p-5"
    >
      <h2 id={id} className="flex items-center gap-2 font-semibold">
        <Split className="size-4 text-primary" aria-hidden />
        What if…
      </h2>
      <AiGate feature={key} unit="comparison">
        <form onSubmit={submit} className="flex flex-col gap-2 sm:flex-row">
          <Input
            aria-label="What would you change?"
            placeholder={example}
            minLength={3}
            maxLength={300}
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
          />
          <Button type="submit" disabled={run.isPending || question.trim().length < 3}>
            {run.isPending ? (
              <LoaderCircle className="animate-spin motion-reduce:animate-none" aria-hidden />
            ) : null}
            Compare
          </Button>
        </form>
        <AiPrice feature={feature} balance={balance} unit="comparison" />
        <AiError error={run.error} />
        {current ? <Comparison out={current} feature={key} /> : null}
      </AiGate>
    </section>
  )
}

export function Comparison({ out, feature }: { out: WhatIfOut; feature: string }) {
  return (
    <div aria-live="polite" className="grid gap-4">
      {out.clarify ? <p>{out.clarify}</p> : null}

      {out.variants.length > 0 ? (
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <caption className="sr-only">{out.title}: today and each scenario</caption>
            <thead className="text-left text-xs text-muted-foreground">
              <tr>
                <th scope="col" className="py-1.5 pr-3 font-normal">
                  <span className="sr-only">Figure</span>
                </th>
                <th scope="col" className="py-1.5 pr-3 text-right font-normal">
                  Now
                </th>
                {out.variants.map((v) => (
                  <th
                    key={v.label}
                    scope="col"
                    className="py-1.5 pr-3 text-right font-medium text-foreground"
                  >
                    {v.label}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {out.baseline.map((b, i) => (
                <tr key={b.label} className={i === 0 ? 'border-t font-medium' : 'border-t'}>
                  <th scope="row" className="py-2 pr-3 text-left font-normal">
                    {b.label}
                  </th>
                  <td className="num py-2 pr-3 text-right text-muted-foreground">
                    {driverValue(b)}
                  </td>
                  {out.variants.map((v) => {
                    const f = v.figures.find((x) => x.label === b.label)
                    const m = f ? moved(f) : null
                    return (
                      <td key={v.label} className="num py-2 pr-3 text-right">
                        {f ? driverValue(f) : '—'}
                        {m ? (
                          <span className="block text-xs text-muted-foreground">{m}</span>
                        ) : null}
                      </td>
                    )
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : null}

      {out.variants.map((v) => (
        <div key={v.label} className="grid gap-2">
          <p className="text-sm">
            <span className="font-medium">{v.label}:</span>{' '}
            {v.changes
              .map((c) => `${c.label} ${fieldValue(c, c.before)} → ${fieldValue(c, c.after)}`)
              .join('; ')}
          </p>
          {v.proposal ? <ProposalCard proposal={v.proposal} /> : null}
        </div>
      ))}

      {out.dropped.length > 0 ? (
        <div className="grid gap-1 text-sm text-muted-foreground">
          <p>Left out:</p>
          <ul className="grid list-disc gap-0.5 pl-5">
            {out.dropped.map((d) => (
              <li key={d}>{d}</li>
            ))}
          </ul>
        </div>
      ) : null}

      {out.usage_id ? <Feedback feature={feature} usageId={out.usage_id} /> : null}
      <p className="text-xs text-muted-foreground">
        Worked out with the same maths as this page. {out.disclaimer}
      </p>
    </div>
  )
}
