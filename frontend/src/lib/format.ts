const inr = new Intl.NumberFormat('en-IN', {
  style: 'currency',
  currency: 'INR',
  maximumFractionDigits: 0,
})
const inrPaise = new Intl.NumberFormat('en-IN', {
  style: 'currency',
  currency: 'INR',
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
})

/** Backend sends money as decimal strings ("150000.50"); never do arithmetic on them here. */
export function formatINR(
  value: string | number | null | undefined,
  opts: { paise?: boolean } = {},
) {
  if (value === null || value === undefined || value === '') return '—'
  const n = typeof value === 'number' ? value : Number(value)
  if (!Number.isFinite(n)) return '—'
  return (opts.paise ? inrPaise : inr).format(n)
}

/** Compact Indian notation for headlines: ₹99.9 lakh, ₹1.2 crore. Display only. */
export function formatLakhCrore(value: number) {
  const abs = Math.abs(value)
  if (abs >= 1e7) return `₹${trim(value / 1e7)} crore`
  if (abs >= 1e5) return `₹${trim(value / 1e5)} lakh`
  return inr.format(value)
}

const trim = (n: number) => (Math.round(n * 10) / 10).toLocaleString('en-IN')

/** Rupees, with paise only when there are any: ₹299 but ₹539.10. For prices and ledger amounts. */
export function formatMoney(value: string | number | null | undefined) {
  const n = Number(value)
  return formatINR(value, { paise: Number.isFinite(n) && !Number.isInteger(n) })
}

const dateTimeFmt = new Intl.DateTimeFormat('en-IN', {
  day: 'numeric',
  month: 'short',
  year: 'numeric',
  hour: 'numeric',
  minute: '2-digit',
})
/** Timestamps from the API (ISO with offset), shown in the viewer's time zone. */
export const formatDateTime = (iso: string) => dateTimeFmt.format(new Date(iso))
