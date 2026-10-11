import { formatMoney } from '@/lib/format'

import type { Driver } from './types'

const dateFmt = new Intl.DateTimeFormat('en-IN', {
  day: 'numeric',
  month: 'short',
  year: 'numeric',
  timeZone: 'UTC',
})
const numFmt = new Intl.NumberFormat('en-IN', { maximumFractionDigits: 2 })

/** A driver as words: signs are spelt out ("Down ₹20,000", "Minus 3%") so they never rest on colour
 *  or a hyphen that's easy to miss. */
export function driverValue(d: Driver): string {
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
