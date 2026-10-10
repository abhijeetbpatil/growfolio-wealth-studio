import { CalendarClock, Circle, CircleAlert, CircleCheck, Lightbulb } from 'lucide-react'

import { formatINR } from '@/lib/format'
import { cn } from '@/lib/utils'

import { formatDate } from '@/features/wealth/format'

import type { AdvanceTax, Instalment, Recommendation } from '../types'

const AMOUNT: Record<Recommendation['kind'], string | null> = {
  regime: null,
  deduction: 'Put in',
  timing: 'Book up to',
}

/** What would lower the bill, biggest saving first. Every saving is a re-run of the real maths. */
export function Recommendations({ items }: { items: Recommendation[] }) {
  return (
    <section aria-labelledby="tax-recs" className="grid gap-3">
      <h2 id="tax-recs" className="text-lg font-semibold">
        Ways to pay less
      </h2>
      {items.length === 0 ? (
        <p className="rounded-lg border border-dashed p-5 text-sm text-muted-foreground">
          Nothing worth changing: you’re already in the cheaper regime and using the deductions that
          would help.
        </p>
      ) : (
        <ul className="grid gap-3">
          {items.map((r) => (
            <li key={r.key} className="grid gap-1.5 rounded-lg border bg-card p-4">
              <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
                <h3 className="flex items-center gap-2 font-semibold">
                  <Lightbulb className="size-4 shrink-0 text-chart-2" aria-hidden />
                  {r.title}
                </h3>
                <span className="num text-sm font-semibold text-gain">
                  Saves {formatINR(r.saving)}
                </span>
              </div>
              <p className="text-sm text-muted-foreground">{r.detail}</p>
              {r.amount && AMOUNT[r.kind] ? (
                <p className="text-sm">
                  {AMOUNT[r.kind]} <span className="num font-medium">{formatINR(r.amount)}</span>
                  {r.kind === 'deduction' ? ' more this year' : ''}
                </p>
              ) : null}
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}

const STATUS: Record<
  Instalment['status'],
  { label: string; icon: typeof Circle; className: string }
> = {
  paid: { label: 'Paid', icon: CircleCheck, className: 'text-gain' },
  short: { label: 'Behind', icon: CircleAlert, className: 'text-loss' },
  next: { label: 'Next', icon: CalendarClock, className: 'text-foreground' },
  upcoming: { label: 'Later', icon: Circle, className: 'text-muted-foreground' },
}

/** The advance tax calendar for the chosen regime, or why none is due. */
export function AdvanceTaxSchedule({ advance }: { advance: AdvanceTax }) {
  return (
    <section aria-labelledby="tax-advance" className="grid gap-3">
      <h2 id="tax-advance" className="text-lg font-semibold">
        Advance tax
      </h2>
      {advance.required ? (
        <>
          <p className="max-w-prose text-sm text-muted-foreground">
            After TDS you owe{' '}
            <span className="num font-medium text-foreground">{formatINR(advance.liability)}</span>{' '}
            for the year. Pay it in instalments by these dates, or interest under sections 234B and
            234C applies.
          </p>
          <ol className="divide-y rounded-lg border bg-card">
            {advance.instalments.map((x) => {
              const s = STATUS[x.status]
              return (
                <li key={x.due} className="flex items-center gap-3 px-4 py-3">
                  <span className="grid flex-1 gap-0.5">
                    <span className="font-medium">By {formatDate(x.due)}</span>
                    <span className="text-sm text-muted-foreground">
                      <span className="num">{Number(x.cumulative_pct)}%</span> of the year’s tax in
                      total
                    </span>
                  </span>
                  <span className="num font-medium">{formatINR(x.cumulative_amount)}</span>
                  <span
                    className={cn('flex w-20 items-center gap-1 text-sm font-medium', s.className)}
                  >
                    <s.icon className="size-4 shrink-0" aria-hidden />
                    {s.label}
                  </span>
                </li>
              )
            })}
          </ol>
          <p className="text-sm">
            Paid so far <span className="num font-medium">{formatINR(advance.paid)}</span>, still to
            pay <span className="num font-medium">{formatINR(advance.balance)}</span>.
          </p>
        </>
      ) : (
        <p className="max-w-prose rounded-lg border border-dashed p-5 text-sm text-muted-foreground">
          {advance.reason === 'senior_exempt'
            ? 'None due. Residents aged 60 or over without business income pay what’s left when they file.'
            : 'None due. After TDS you owe less than ₹10,000 for the year; pay any balance when you file.'}
        </p>
      )}
    </section>
  )
}
