import { formatINR } from '@/lib/format'

import type { Kind } from './types'

const num = new Intl.NumberFormat('en-IN', { maximumFractionDigits: 2 })

/** Display a result value. The backend sends decimals as strings; this only formats them. */
export function formatValue(value: string, kind: Kind) {
  if (kind === 'text') return value
  const n = Number(value)
  if (!Number.isFinite(n)) return value
  switch (kind) {
    case 'inr':
      // Paise matter on small sums (a bill split), not on a crore-sized corpus.
      return formatINR(n, { paise: Math.abs(n) < 1e5 && !Number.isInteger(n) })
    case 'pct':
      return `${num.format(n)}%`
    case 'years':
      return `${num.format(n)} ${n === 1 ? 'year' : 'years'}`
    case 'months':
      return `${num.format(n)} ${n === 1 ? 'month' : 'months'}`
    default:
      return num.format(n)
  }
}

/** Same as formatValue, but without the unit word, for table cells under a labelled header. */
export function formatCell(value: string, kind: Kind) {
  return kind === 'years' || kind === 'months'
    ? num.format(Number(value))
    : formatValue(value, kind)
}
