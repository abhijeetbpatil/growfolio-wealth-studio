// Provider prices are in US dollars and single calls cost fractions of a cent.
const usd = new Intl.NumberFormat('en-US', {
  style: 'currency',
  currency: 'USD',
  minimumFractionDigits: 2,
  maximumFractionDigits: 4,
})
export const formatUsd = (v: string | number) => usd.format(Number(v))

const count = new Intl.NumberFormat('en-IN')
export const formatCount = (n: number) => count.format(n)
