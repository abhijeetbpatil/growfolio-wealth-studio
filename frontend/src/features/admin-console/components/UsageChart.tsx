import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'

import { formatDate } from '@/features/wealth/format'

import { formatUsd } from '../format'
import type { UsageDay } from '../types'

const day = new Intl.DateTimeFormat('en-IN', { day: 'numeric', month: 'short' })
const dayOf = (iso: string) => {
  const [y, m, d] = iso.split('-').map(Number) as [number, number, number]
  return day.format(new Date(y, m - 1, d))
}

/** AI calls per day (UTC days, as stored). Loaded lazily with recharts. */
export default function UsageChart({ days }: { days: UsageDay[] }) {
  const data = days.map((d) => ({ x: d.day, y: d.calls, cost: d.cost_usd }))
  return (
    <div className="h-64">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ top: 8, right: 8, bottom: 0, left: 0 }}>
          <CartesianGrid vertical={false} stroke="var(--border)" />
          <XAxis
            dataKey="x"
            tickFormatter={dayOf}
            tickLine={false}
            axisLine={false}
            tick={{ fill: 'var(--muted-foreground)', fontSize: 12 }}
            minTickGap={24}
          />
          <YAxis
            width={40}
            tickLine={false}
            axisLine={false}
            allowDecimals={false}
            tick={{ fill: 'var(--muted-foreground)', fontSize: 12 }}
          />
          <Tooltip
            cursor={{ fill: 'var(--muted)', opacity: 0.5 }}
            formatter={(v, _, item) => [
              `${String(v)} calls, ${formatUsd((item.payload as { cost: string }).cost)}`,
              'Usage',
            ]}
            labelFormatter={(l) => formatDate(String(l))}
            contentStyle={{
              background: 'var(--card)',
              border: '1px solid var(--border)',
              borderRadius: 8,
              color: 'var(--foreground)',
            }}
          />
          <Bar dataKey="y" fill="var(--chart-2)" radius={[3, 3, 0, 0]} isAnimationActive={false} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}
