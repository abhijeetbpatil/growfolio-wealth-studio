import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'

import { formatDate } from '@/features/wealth/format'
import { formatMoney } from '@/lib/format'

import type { SalesReport } from '../types'

const day = new Intl.DateTimeFormat('en-IN', { day: 'numeric', month: 'short' })
const dayOf = (iso: string) => {
  const [y, m, d] = iso.split('-').map(Number) as [number, number, number]
  return day.format(new Date(y, m - 1, d))
}
const tick = (n: number) =>
  n >= 1e5 ? `₹${Math.round(n / 1e3) / 100}L` : n >= 1e3 ? `₹${Math.round(n / 100) / 10}k` : `₹${n}`

/** Revenue per day (India time). Loaded lazily with recharts. */
export default function RevenueChart({ days }: { days: SalesReport['by_day'] }) {
  const data = days.map((d) => ({ x: d.day, y: Number(d.revenue), orders: d.orders }))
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
            width={56}
            tickFormatter={tick}
            tickLine={false}
            axisLine={false}
            allowDecimals={false}
            tick={{ fill: 'var(--muted-foreground)', fontSize: 12 }}
          />
          <Tooltip
            cursor={{ fill: 'var(--muted)', opacity: 0.5 }}
            formatter={(v, _, item) => [
              `${formatMoney(String(v))} from ${(item.payload as { orders: number }).orders} orders`,
              'Revenue',
            ]}
            labelFormatter={(l) => formatDate(String(l))}
            contentStyle={{
              background: 'var(--card)',
              border: '1px solid var(--border)',
              borderRadius: 8,
              color: 'var(--foreground)',
            }}
          />
          <Bar dataKey="y" fill="var(--chart-1)" radius={[3, 3, 0, 0]} isAnimationActive={false} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}
