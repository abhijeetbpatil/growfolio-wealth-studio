import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'

import { formatINR } from '@/lib/format'

import type { Snapshot } from '../types'
import { formatDate } from '../format'

const trim = (n: number) => (Math.round(n * 10) / 10).toLocaleString('en-IN')
const tick = (n: number) => {
  const abs = Math.abs(n)
  if (abs >= 1e7) return `₹${trim(n / 1e7)}Cr`
  if (abs >= 1e5) return `₹${trim(n / 1e5)}L`
  if (abs >= 1e3) return `₹${trim(n / 1e3)}k`
  return `₹${n}`
}
const month = new Intl.DateTimeFormat('en-IN', { month: 'short', year: '2-digit' })
const monthOf = (iso: string) => {
  const [y, m] = iso.split('-').map(Number) as [number, number]
  return month.format(new Date(y, m - 1, 1))
}

/** Net worth over time. Loaded lazily with recharts. */
export default function TrendChart({ points }: { points: Snapshot[] }) {
  const data = points.map((p) => ({ x: p.as_of, y: Number(p.net_worth) }))
  return (
    <div className="h-56">
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={data} margin={{ top: 8, right: 8, bottom: 0, left: 0 }}>
          <CartesianGrid vertical={false} stroke="var(--border)" />
          <XAxis
            dataKey="x"
            tickFormatter={monthOf}
            tickLine={false}
            axisLine={false}
            tick={{ fill: 'var(--muted-foreground)', fontSize: 12 }}
            minTickGap={32}
          />
          <YAxis
            width={64}
            tickFormatter={tick}
            tickLine={false}
            axisLine={false}
            tick={{ fill: 'var(--muted-foreground)', fontSize: 12 }}
          />
          <Tooltip
            formatter={(v) => [formatINR(Number(v)), 'Net worth']}
            labelFormatter={(l) => formatDate(String(l))}
            contentStyle={{
              background: 'var(--card)',
              border: '1px solid var(--border)',
              borderRadius: 8,
              color: 'var(--foreground)',
            }}
          />
          <Area
            type="monotone"
            dataKey="y"
            stroke="var(--chart-1)"
            strokeWidth={2}
            fill="var(--chart-1)"
            fillOpacity={0.12}
            isAnimationActive={false}
          />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  )
}
