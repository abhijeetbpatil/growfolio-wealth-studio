import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { useState, type FormEvent, type ReactNode } from 'react'

import { CheckboxField } from '@/components/shared/CheckboxField'
import { FormField } from '@/components/shared/FormField'
import { NativeSelect } from '@/components/shared/NativeSelect'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { can, useMe } from '@/features/auth/hooks/useSession'
import { TenantPicker } from '@/features/admin-tenants/components/TenantPicker'
import { formatMoney } from '@/lib/format'
import { cn } from '@/lib/utils'

import { formatCount, formatUsd } from '../format'
import { operationsQuery, useSaveAiSettings, useSaveFeature } from '../hooks/useAdminConsole'
import type { AISettings, FeatureOperations } from '../types'

const PERIODS = [
  { value: '7', label: 'Last 7 days' },
  { value: '30', label: 'Last 30 days' },
  { value: '90', label: 'Last 90 days' },
  { value: '365', label: 'Last 12 months' },
]

const pct = (n: number | null) => (n === null ? '—' : `${Math.round(n * 100)}%`)
const ms = (n: number | null) => (n === null ? '—' : `${(n / 1000).toFixed(1)} s`)

export function AiOperationsPage() {
  const manage = can(useMe(), 'ai.manage')
  const [tenant, setTenant] = useState<string>()
  const [days, setDays] = useState(30)
  const { data, isError, isPlaceholderData } = useQuery({
    ...operationsQuery(days, tenant),
    placeholderData: keepPreviousData,
  })
  const calls = data?.features.reduce((n, f) => n + f.calls, 0) ?? 0
  const failed = data?.features.reduce((n, f) => n + f.failed, 0) ?? 0

  return (
    <div className="grid gap-8">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-3xl font-semibold">AI operations</h1>
          <p className="mt-1 max-w-prose text-sm text-muted-foreground">
            Who uses each AI feature, what they make of it, and what it costs and earns. Costs are
            estimates from the provider’s list prices.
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
          Couldn’t load AI operations. Refresh the page to try again.
        </p>
      ) : data ? (
        <div className={cn('grid gap-8', isPlaceholderData && 'opacity-60')}>
          <Platform key={JSON.stringify(data.settings)} settings={data.settings} manage={manage} />

          <dl className="grid grid-cols-2 gap-4 lg:grid-cols-4">
            <Stat label="Calls" value={formatCount(calls)} />
            <Stat
              label="Failed calls"
              value={formatCount(failed)}
              note={calls ? `${Math.round((failed / calls) * 100)}% of calls` : undefined}
            />
            <Stat label="Estimated cost" value={formatUsd(data.cost_usd)} />
            <Stat
              label="Charged to wallets"
              value={formatMoney(data.revenue_inr)}
              note="Admins aren’t charged"
            />
          </dl>

          <section aria-labelledby="by-feature" className="grid gap-3">
            <h2 id="by-feature" className="text-xl font-semibold">
              By feature
            </h2>
            <div className="overflow-x-auto rounded-lg border bg-card">
              <table className="w-full text-sm">
                <thead className="border-b text-left text-muted-foreground">
                  <tr>
                    <th scope="col" className="px-4 py-3 font-medium">
                      Feature
                    </th>
                    <Th>Saw it</Th>
                    <Th>Used it</Th>
                    <Th>Calls</Th>
                    <Th>Kept / edited / dropped</Th>
                    <Th>Helpful</Th>
                    <Th>Blocked</Th>
                    <Th>Typical / slow</Th>
                    <Th>Cost</Th>
                    <Th>Charged</Th>
                    <th scope="col" className="px-4 py-3 font-medium">
                      Price
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y">
                  {data.features.map((f) => (
                    <FeatureRow key={f.key} f={f} manage={manage} />
                  ))}
                </tbody>
              </table>
            </div>
            <p className="text-sm text-muted-foreground">
              “Used it” is people who got at least one result; adoption is that over people who saw
              the feature. “Blocked” counts attempts refused by a limit, a missing permission or an
              empty wallet.
            </p>
          </section>
        </div>
      ) : null}
    </div>
  )
}

function Th({ children }: { children: string }) {
  return (
    <th scope="col" className="px-4 py-3 text-right font-medium whitespace-nowrap">
      {children}
    </th>
  )
}

function Td({ children }: { children: ReactNode }) {
  return <td className="num px-4 py-3 text-right whitespace-nowrap">{children}</td>
}

function FeatureRow({ f, manage }: { f: FeatureOperations; manage: boolean }) {
  const [editing, setEditing] = useState(false)
  return (
    <>
      <tr>
        <td className="px-4 py-3">
          <p className="font-medium">{f.label}</p>
          <p className="text-muted-foreground">
            {f.audience === 'admin' ? 'Staff' : 'Members'}
            {f.enabled ? null : (
              <Badge variant="outline" className="ml-2">
                Off
              </Badge>
            )}
          </p>
        </td>
        <Td>{formatCount(f.exposed_users)}</Td>
        <Td>
          {formatCount(f.users)}
          <span className="block text-muted-foreground">{pct(f.adoption)}</span>
        </Td>
        <Td>
          {formatCount(f.calls)}
          {f.failed ? (
            <span className="block text-muted-foreground">{formatCount(f.failed)} failed</span>
          ) : null}
        </Td>
        <Td>
          {formatCount(f.accepted)} / {formatCount(f.edited)} / {formatCount(f.rejected)}
        </Td>
        <Td>
          {formatCount(f.helpful)} yes, {formatCount(f.not_helpful)} no
        </Td>
        <Td>{formatCount(f.blocked)}</Td>
        <Td>
          {ms(f.p50_ms)} / {ms(f.p95_ms)}
        </Td>
        <Td>{formatUsd(f.cost_usd)}</Td>
        <Td>{formatMoney(f.revenue_inr)}</Td>
        <td className="px-4 py-3 whitespace-nowrap">
          <span className="num">{formatMoney(f.price_inr)}</span>
          {manage ? (
            <Button variant="link" size="sm" onClick={() => setEditing(!editing)}>
              {editing ? 'Close' : 'Change'}
            </Button>
          ) : null}
        </td>
      </tr>
      {editing ? (
        <tr>
          <td colSpan={11} className="bg-muted/40 px-4 py-4">
            <FeatureForm f={f} onDone={() => setEditing(false)} />
          </td>
        </tr>
      ) : null}
    </>
  )
}

function FeatureForm({ f, onDone }: { f: FeatureOperations; onDone: () => void }) {
  const save = useSaveFeature()
  const [enabled, setEnabled] = useState(f.enabled)
  const [price, setPrice] = useState(f.price_inr)
  const submit = (e: FormEvent) => {
    e.preventDefault()
    save.mutate(
      { key: f.key, label: f.label, body: { enabled, price_inr: price } },
      { onSuccess: onDone },
    )
  }
  return (
    <form onSubmit={submit} className="flex flex-wrap items-end gap-4">
      <CheckboxField
        label={`${f.label} is on`}
        checked={enabled}
        onChange={(e) => setEnabled(e.target.checked)}
      />
      <div className="w-40">
        <FormField
          label="Price per result (₹)"
          type="number"
          inputMode="decimal"
          min={0}
          max={10000}
          step="0.01"
          required
          value={price}
          onChange={(e) => setPrice(e.target.value)}
        />
      </div>
      <Button type="submit" disabled={save.isPending}>
        Save
      </Button>
    </form>
  )
}

function Platform({ settings, manage }: { settings: AISettings; manage: boolean }) {
  const save = useSaveAiSettings()
  const [enabled, setEnabled] = useState(settings.enabled)
  const [budget, setBudget] = useState(settings.monthly_budget_usd)
  const [limit, setLimit] = useState(String(settings.user_daily_limit))
  const spent = Number(settings.month_cost_usd)
  const cap = Number(settings.monthly_budget_usd)
  const used = cap > 0 ? Math.min(1, spent / cap) : 1

  const on = settings.configured && settings.enabled
  const why = !settings.configured
    ? 'No AI provider key is set on the server.'
    : settings.enabled
      ? 'People allowed to use a feature can use it.'
      : 'Switched off here. Every AI feature is refused until it’s switched back on.'

  return (
    <section aria-labelledby="platform" className="grid gap-4 rounded-lg border bg-card p-4 sm:p-6">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 id="platform" className="text-xl font-semibold">
          Platform limits
        </h2>
        <p className="text-sm text-muted-foreground">These apply to everyone, admins included.</p>
      </div>
      <p>
        <span className="font-medium">AI is {on ? 'on' : 'off'}.</span>{' '}
        <span className="text-muted-foreground">{why}</span>
      </p>
      <div className="grid gap-1.5">
        <p className="text-sm">
          Spent this month:{' '}
          <span className="num font-medium">
            {formatUsd(settings.month_cost_usd)} of {formatUsd(settings.monthly_budget_usd)}
          </span>{' '}
          <span className="text-muted-foreground">
            ({Math.round(used * 100)}%{used >= 1 ? ', AI is paused until next month' : ''})
          </span>
        </p>
        <div
          className="h-2 overflow-hidden rounded-full bg-muted"
          role="progressbar"
          aria-label="Monthly AI budget used"
          aria-valuemin={0}
          aria-valuemax={100}
          aria-valuenow={Math.round(used * 100)}
        >
          <div
            className={cn('h-full', used >= 0.9 ? 'bg-destructive' : 'bg-primary')}
            style={{ width: `${used * 100}%` }}
          />
        </div>
      </div>

      {manage ? (
        <form
          onSubmit={(e) => {
            e.preventDefault()
            save.mutate({
              enabled,
              monthly_budget_usd: budget,
              user_daily_limit: Number(limit),
            })
          }}
          className="grid items-end gap-4 border-t pt-4 sm:grid-cols-[auto_1fr_1fr_auto]"
        >
          <CheckboxField
            label="AI features on"
            className="pb-2"
            checked={enabled}
            onChange={(e) => setEnabled(e.target.checked)}
          />
          <FormField
            label="Monthly budget (US$)"
            type="number"
            inputMode="decimal"
            min={0}
            max={100000}
            step="0.01"
            required
            value={budget}
            onChange={(e) => setBudget(e.target.value)}
          />
          <FormField
            label="Results per person per day"
            type="number"
            inputMode="numeric"
            min={0}
            max={10000}
            required
            value={limit}
            onChange={(e) => setLimit(e.target.value)}
          />
          <Button type="submit" disabled={save.isPending}>
            Save limits
          </Button>
        </form>
      ) : (
        <p className="text-sm text-muted-foreground">
          Each person can get up to{' '}
          <span className="num">{formatCount(settings.user_daily_limit)}</span> AI results a day.
          Only the super admin changes these limits.
        </p>
      )}
    </section>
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
