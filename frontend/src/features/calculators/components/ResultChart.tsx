import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'

import { formatValue } from '../format'
import type { Kind, ResultTable } from '../types'

const trim = (n: number) => (Math.round(n * 10) / 10).toLocaleString('en-IN')

function axisTick(n: number, kind: Kind) {
  if (kind === 'pct') return `${n}%`
  if (kind !== 'inr') return n.toLocaleString('en-IN')
  const abs = Math.abs(n)
  if (abs >= 1e7) return `₹${trim(n / 1e7)}Cr`
  if (abs >= 1e5) return `₹${trim(n / 1e5)}L`
  if (abs >= 1e3) return `₹${trim(n / 1e3)}k`
  return `₹${n}`
}

/** The first column is the x-axis. Money columns are the series; tables without money plot
 *  their first numeric kind instead (a score, a percentage). */
export default function ResultChart({ table }: { table: ResultTable }) {
  const [x, ...rest] = table.columns
  const numeric = rest.filter((c) => c.kind !== 'text')
  const money = numeric.filter((c) => c.kind === 'inr')
  const series = money.length > 0 ? money : numeric.filter((c) => c.kind === numeric[0]?.kind)
  if (!x || series.length === 0) return null
  const kind = series[0]!.kind
  const data = table.rows.map((r) => ({
    x: r[x.key],
    ...Object.fromEntries(series.map((c) => [c.key, Number(r[c.key])])),
  }))
  const xLabel = (v: unknown) => (x.kind === 'text' ? String(v) : `${x.label} ${String(v)}`)

  const common = {
    data,
    margin: { top: 8, right: 8, bottom: 0, left: 0 },
  }
  const axes = (
    <>
      <CartesianGrid vertical={false} stroke="var(--border)" />
      <XAxis
        dataKey="x"
        tickLine={false}
        axisLine={false}
        tick={{ fill: 'var(--muted-foreground)', fontSize: 12 }}
        minTickGap={16}
      />
      <YAxis
        width={64}
        tickLine={false}
        axisLine={false}
        tick={{ fill: 'var(--muted-foreground)', fontSize: 12 }}
        tickFormatter={(n: number) => axisTick(n, kind)}
      />
      <Tooltip
        labelFormatter={xLabel}
        formatter={(v) => formatValue(String(v), kind)}
        contentStyle={{
          background: 'var(--popover)',
          color: 'var(--popover-foreground)',
          border: '1px solid var(--border)',
          borderRadius: 8,
          fontSize: 13,
        }}
        cursor={{ fill: 'var(--muted)', stroke: 'var(--border)' }}
      />
    </>
  )
  const color = (i: number) => `var(--chart-${(i % 5) + 1})`

  return (
    <figure className="grid gap-3">
      <ul className="flex flex-wrap gap-x-5 gap-y-1 text-sm text-muted-foreground">
        {series.map((c, i) => (
          <li key={c.key} className="flex items-center gap-2">
            <span className="size-2.5 rounded-full" style={{ background: color(i) }} aria-hidden />
            {c.label}
          </li>
        ))}
      </ul>
      <div className="h-64" aria-hidden>
        <ResponsiveContainer>
          {table.chart === 'bar' ? (
            <BarChart {...common}>
              {axes}
              {series.map((c, i) => (
                <Bar
                  key={c.key}
                  dataKey={c.key}
                  name={c.label}
                  fill={color(i)}
                  radius={[3, 3, 0, 0]}
                  isAnimationActive={false}
                />
              ))}
            </BarChart>
          ) : (
            <AreaChart {...common}>
              {axes}
              {series.map((c, i) => (
                <Area
                  key={c.key}
                  dataKey={c.key}
                  name={c.label}
                  type="monotone"
                  stroke={color(i)}
                  strokeWidth={2}
                  fill={color(i)}
                  fillOpacity={i === 0 ? 0.12 : 0.06}
                  isAnimationActive={false}
                />
              ))}
            </AreaChart>
          )}
        </ResponsiveContainer>
      </div>
      <figcaption className="sr-only">
        {table.title}. The same figures are in the table below.
      </figcaption>
    </figure>
  )
}
