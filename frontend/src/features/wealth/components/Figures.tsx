import { Minus, TrendingDown, TrendingUp } from 'lucide-react'
import type { ReactNode } from 'react'

import { formatINR } from '@/lib/format'
import { cn } from '@/lib/utils'

import { formatPct } from '../format'

const sign = (v: string) => (v.startsWith('-') ? -1 : Number(v) === 0 ? 0 : 1)

/**
 * A gain or loss: arrow, explicit sign and colour, so the meaning never rests on colour alone.
 * `pct` is shown alongside when given.
 */
export function Change({
  value,
  pct,
  className,
}: {
  value: string
  pct?: string | null
  className?: string
}) {
  const s = sign(value)
  const Icon = s > 0 ? TrendingUp : s < 0 ? TrendingDown : Minus
  const abs = value.replace(/^-/, '')
  return (
    <span
      className={cn(
        'num inline-flex items-center gap-1 font-medium',
        s > 0 && 'text-gain',
        s < 0 && 'text-loss',
        className,
      )}
    >
      <Icon className="size-4 shrink-0" aria-hidden />
      <span className="sr-only">{s > 0 ? 'Gain of' : s < 0 ? 'Loss of' : 'No change,'}</span>
      {s > 0 ? '+' : s < 0 ? '−' : ''}
      {formatINR(abs)}
      {pct ? (
        <span className="text-[0.9em] opacity-90">
          {' '}
          ({s > 0 ? '+' : s < 0 ? '−' : ''}
          {formatPct(pct.replace(/^-/, ''))})
        </span>
      ) : null}
    </span>
  )
}

/** A labelled figure in a summary row. */
export function Stat({
  label,
  children,
  hint,
}: {
  label: string
  children: ReactNode
  hint?: ReactNode
}) {
  return (
    <div className="grid content-start gap-1 px-5 py-4">
      <dt className="text-sm text-muted-foreground">{label}</dt>
      <dd className="num text-xl font-semibold">{children}</dd>
      {hint ? <dd className="text-sm text-muted-foreground">{hint}</dd> : null}
    </div>
  )
}

export function StatRow({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <dl
      className={cn(
        'grid divide-y rounded-lg border bg-card sm:auto-cols-fr sm:grid-flow-col sm:divide-x sm:divide-y-0',
        className,
      )}
    >
      {children}
    </dl>
  )
}
