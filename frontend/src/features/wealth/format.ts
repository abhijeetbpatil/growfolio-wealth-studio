const pctFmt = new Intl.NumberFormat('en-IN', { maximumFractionDigits: 1 })
export const formatPct = (v: string | number | null | undefined) =>
  v === null || v === undefined ? '—' : `${pctFmt.format(Number(v))}%`

const dateFmt = new Intl.DateTimeFormat('en-IN', {
  day: 'numeric',
  month: 'short',
  year: 'numeric',
})
/** API dates are yyyy-mm-dd; parse as local dates so they don't shift a day west of UTC. */
export const formatDate = (iso: string) => {
  const [y, m, d] = iso.split('-').map(Number) as [number, number, number]
  return dateFmt.format(new Date(y, m - 1, d))
}
