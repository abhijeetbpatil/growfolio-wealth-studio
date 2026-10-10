import { formatINR } from '@/lib/format'

import { formatPct } from '../format'

export type Segment = { key: string; label: string; value: number }

const COLOURS = ['var(--chart-1)', 'var(--chart-2)', 'var(--chart-3)', 'var(--chart-4)']
const REST = 'var(--chart-5)'

/**
 * One horizontal bar split by share, with a legend that carries the actual figures (the bar
 * itself is decorative for screen readers). Beyond four segments the smallest are grouped.
 */
export function ProportionBar({ segments, label }: { segments: Segment[]; label: string }) {
  const sorted = segments.filter((s) => s.value > 0).toSorted((a, b) => b.value - a.value)
  const shown = sorted.length > 5 ? sorted.slice(0, 4) : sorted
  const rest = sorted.slice(shown.length)
  const rows = rest.length
    ? [
        ...shown,
        { key: 'rest', label: 'Everything else', value: rest.reduce((t, s) => t + s.value, 0) },
      ]
    : shown
  const total = rows.reduce((t, s) => t + s.value, 0)
  if (total === 0) return null
  const colour = (i: number) => (rows[i]?.key === 'rest' ? REST : (COLOURS[i] ?? REST))

  return (
    <figure className="grid gap-4">
      <div className="flex h-3 gap-0.5 overflow-hidden rounded-full" aria-hidden>
        {rows.map((s, i) => (
          <div
            key={s.key}
            className="h-full first:rounded-l-full last:rounded-r-full"
            style={{ width: `${(s.value / total) * 100}%`, background: colour(i) }}
          />
        ))}
      </div>
      <figcaption className="sr-only">{label}</figcaption>
      <ul className="grid gap-x-8 gap-y-2 text-sm sm:grid-cols-2">
        {rows.map((s, i) => (
          <li key={s.key} className="flex items-baseline gap-2.5">
            <span
              className="size-2.5 shrink-0 translate-y-px rounded-full"
              style={{ background: colour(i) }}
              aria-hidden
            />
            <span className="min-w-0 flex-1 truncate">{s.label}</span>
            <span className="num text-muted-foreground">{formatPct((s.value / total) * 100)}</span>
            <span className="num w-28 text-right font-medium">{formatINR(s.value)}</span>
          </li>
        ))}
      </ul>
    </figure>
  )
}
