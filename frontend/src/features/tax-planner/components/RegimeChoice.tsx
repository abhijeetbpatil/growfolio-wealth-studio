import { CircleCheck, Equal } from 'lucide-react'
import type { UseFormRegisterReturn } from 'react-hook-form'

import { formatINR } from '@/lib/format'

import { formatPct } from '@/features/wealth/format'

import type { Regime, TaxReport } from '../types'

const NAME: Record<Regime, string> = { new: 'New regime', old: 'Old regime' }

/**
 * Both regimes side by side; picking one is also how you say which you'll file under, which
 * drives the advance tax schedule and the suggestions.
 */
export function RegimeChoice({
  report,
  radio,
}: {
  report: TaxReport
  radio: UseFormRegisterReturn<'regime'>
}) {
  const highest = Math.max(Number(report.new.total_tax), Number(report.old.total_tax), 1)
  return (
    <fieldset className="grid gap-3">
      <legend className="mb-3 font-semibold">Which regime will you file under?</legend>
      <div className="grid grid-cols-2 gap-3">
        {(['new', 'old'] as const).map((r) => {
          const res = report[r]
          const lower = report.better === r
          return (
            <label
              key={r}
              className="grid cursor-pointer content-start gap-2 rounded-lg border-2 border-border bg-card p-4 has-[:checked]:border-primary has-[:focus-visible]:ring-[3px] has-[:focus-visible]:ring-ring/50"
            >
              <span className="flex items-center gap-2 text-sm font-medium">
                <input
                  type="radio"
                  value={r}
                  // The whole card is the label; a short name keeps screen readers from reading it all.
                  aria-label={`${NAME[r]}, ${formatINR(res.total_tax)} tax`}
                  className="size-4 accent-primary"
                  {...radio}
                />
                {NAME[r]}
              </span>
              <span className="num font-display text-2xl font-semibold sm:text-3xl">
                {formatINR(res.total_tax)}
              </span>
              <span
                aria-hidden
                className="h-1.5 overflow-hidden rounded-full bg-muted"
                title={`${NAME[r]} tax relative to the higher of the two`}
              >
                <span
                  className="block h-full rounded-full bg-chart-1 motion-safe:transition-[width]"
                  style={{ width: `${(Number(res.total_tax) / highest) * 100}%` }}
                />
              </span>
              {lower ? (
                <span className="flex items-center gap-1 text-sm font-medium text-gain">
                  <CircleCheck className="size-4 shrink-0" aria-hidden />
                  Lower by <span className="num">{formatINR(report.difference)}</span>
                </span>
              ) : report.better === null ? (
                <span className="flex items-center gap-1 text-sm text-muted-foreground">
                  <Equal className="size-4 shrink-0" aria-hidden />
                  Same as the other
                </span>
              ) : (
                <span className="text-sm text-muted-foreground">
                  <span className="num">{formatINR(report.difference)}</span> more
                </span>
              )}
              <span className="text-sm text-muted-foreground">
                <span className="num">{formatPct(res.effective_rate_pct)}</span> of your income; the
                next rupee is taxed at{' '}
                <span className="num">{formatPct(res.marginal_rate_pct)}</span>
              </span>
            </label>
          )
        })}
      </div>
      {report.better === 'new' && report.break_even_deductions ? (
        <p className="text-sm text-muted-foreground">
          The old regime would need{' '}
          <span className="num font-medium text-foreground">
            {formatINR(report.break_even_deductions)}
          </span>{' '}
          more in deductions to match the new one.
        </p>
      ) : report.better === 'new' ? (
        <p className="text-sm text-muted-foreground">
          No amount of extra deductions would make the old regime cheaper.
        </p>
      ) : null}
    </fieldset>
  )
}
