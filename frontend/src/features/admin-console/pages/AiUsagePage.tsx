import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { lazy, Suspense, useState } from 'react'

import { NativeSelect } from '@/components/shared/NativeSelect'
import { TenantPicker } from '@/features/admin-tenants/components/TenantPicker'
import { cn } from '@/lib/utils'

import { formatCount, formatUsd } from '../format'
import { usageQuery } from '../hooks/useAdminConsole'
import type { UsageLine } from '../types'

const UsageChart = lazy(() => import('../components/UsageChart'))

const PERIODS = [
  { value: '7', label: 'Last 7 days' },
  { value: '30', label: 'Last 30 days' },
  { value: '90', label: 'Last 90 days' },
  { value: '365', label: 'Last 12 months' },
]

const PURPOSES: Record<string, string> = {
  copilot: 'Ask Growfolio',
  insights: 'Dashboard insights',
}

export function AiUsagePage() {
  const [tenant, setTenant] = useState<string>()
  const [days, setDays] = useState(30)
  const { data, isError, isPlaceholderData } = useQuery({
    ...usageQuery(days, tenant),
    placeholderData: keepPreviousData,
  })

  return (
    <div className="grid gap-8">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-3xl font-semibold">AI usage</h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Calls to the language model and what they cost. Costs are estimates from the provider’s
            list prices.
          </p>
        </div>
        <div className="flex flex-wrap items-end gap-3">
          <TenantPicker value={tenant} emptyLabel="All tenants" onChange={setTenant} />
          <div className="w-full sm:w-44">
            <NativeSelect
              label="Period"
              emptyLabel={null}
              options={PERIODS}
              value={String(days)}
              onChange={(e) => setDays(Number(e.target.value))}
            />
          </div>
        </div>
      </header>

      {isError ? (
        <p role="alert" className="text-destructive">
          Couldn’t load AI usage. Refresh the page to try again.
        </p>
      ) : data ? (
        <div className={cn('grid gap-8', isPlaceholderData && 'opacity-60')}>
          <dl className="grid grid-cols-2 gap-4 lg:grid-cols-4">
            <Stat label="Calls" value={formatCount(data.total.calls)} />
            <Stat
              label="Failed calls"
              value={formatCount(data.total.failed)}
              note={
                data.total.calls
                  ? `${Math.round((data.total.failed / data.total.calls) * 100)}% of calls`
                  : undefined
              }
            />
            <Stat
              label="Tokens"
              value={formatCount(data.total.input_tokens + data.total.output_tokens)}
              note={`${formatCount(data.total.input_tokens)} in, ${formatCount(data.total.output_tokens)} out`}
            />
            <Stat label="Estimated cost" value={formatUsd(data.total.cost_usd)} />
          </dl>

          <section
            aria-labelledby="usage-by-day"
            className="grid gap-3 rounded-lg border bg-card p-4"
          >
            <h2 id="usage-by-day" className="font-semibold">
              Calls by day
            </h2>
            {data.total.calls === 0 ? (
              <p className="py-12 text-center text-muted-foreground">
                No AI calls in this period. If that’s unexpected, check that an AI provider key is
                set.
              </p>
            ) : (
              <Suspense fallback={<div className="h-64" />}>
                <UsageChart days={data.by_day} />
              </Suspense>
            )}
          </section>

          <div className="grid gap-8 lg:grid-cols-2">
            <Breakdown title="By feature" rows={data.by_purpose} name={(k) => PURPOSES[k] ?? k} />
            <Breakdown title="By model" rows={data.by_model} name={(k) => k} />
          </div>
        </div>
      ) : null}
    </div>
  )
}

function Stat({ label, value, note }: { label: string; value: string; note?: string }) {
  return (
    <div className="rounded-lg border bg-card p-4">
      <dt className="text-sm text-muted-foreground">{label}</dt>
      <dd className="num mt-1 font-display text-2xl font-semibold">{value}</dd>
      {note ? <dd className="num text-sm text-muted-foreground">{note}</dd> : null}
    </div>
  )
}

function Breakdown({
  title,
  rows,
  name,
}: {
  title: string
  rows: UsageLine[]
  name: (key: string) => string
}) {
  return (
    <section className="grid gap-3">
      <h2 className="text-xl font-semibold">{title}</h2>
      <div className="overflow-x-auto rounded-lg border bg-card">
        <table className="w-full text-sm">
          <thead className="border-b text-left text-muted-foreground">
            <tr>
              <th scope="col" className="px-4 py-3 font-medium">
                {title === 'By model' ? 'Model' : 'Feature'}
              </th>
              <th scope="col" className="px-4 py-3 text-right font-medium">
                Calls
              </th>
              <th scope="col" className="px-4 py-3 text-right font-medium">
                Failed
              </th>
              <th scope="col" className="px-4 py-3 text-right font-medium">
                Cost
              </th>
            </tr>
          </thead>
          <tbody className="divide-y">
            {rows.length === 0 ? (
              <tr>
                <td colSpan={4} className="px-4 py-6 text-center text-muted-foreground">
                  Nothing yet.
                </td>
              </tr>
            ) : (
              rows.map((r) => (
                <tr key={r.key}>
                  <td className="px-4 py-3">{name(r.key)}</td>
                  <td className="num px-4 py-3 text-right">{formatCount(r.calls)}</td>
                  <td className="num px-4 py-3 text-right">{formatCount(r.failed)}</td>
                  <td className="num px-4 py-3 text-right">{formatUsd(r.cost_usd)}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </section>
  )
}
