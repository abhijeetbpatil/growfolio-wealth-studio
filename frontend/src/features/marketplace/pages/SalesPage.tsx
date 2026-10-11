import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { Search } from 'lucide-react'
import { lazy, Suspense, useState } from 'react'

import { Pager } from '@/components/shared/Pager'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { TenantPicker } from '@/features/admin-tenants/components/TenantPicker'
import { isoDay } from '@/features/wealth/forms'
import { useDebounced } from '@/hooks/useDebounced'
import { ApiError } from '@/lib/api/client'
import { formatDateTime, formatMoney } from '@/lib/format'
import { cn } from '@/lib/utils'

import { SalesAsk } from '../components/SalesAsk'
import { saleOrdersQuery, salesQuery } from '../hooks/useSales'
import { ADMIN_PAGE_SIZE } from '../services/marketplace.api'
import type { SalesReport } from '../types'

const RevenueChart = lazy(() => import('../components/RevenueChart'))

function lastDays(n: number) {
  const end = new Date()
  const start = new Date(end.getFullYear(), end.getMonth(), end.getDate() - (n - 1))
  return { start: isoDay(start), end: isoDay(end) }
}

export function SalesPage() {
  const [tenant, setTenant] = useState<string>()
  const [range, setRange] = useState(() => lastDays(30))
  const [q, setQ] = useState('')
  const [page, setPage] = useState(0)
  const term = useDebounced(q.trim(), 300)
  const scope = { tenant, ...range }
  const report = useQuery({ ...salesQuery(scope), placeholderData: keepPreviousData })
  const orders = useQuery({
    ...saleOrdersQuery({ ...scope, q: term, page }),
    placeholderData: keepPreviousData,
    enabled: !report.isError,
  })
  const setDate = (key: 'start' | 'end') => (e: React.ChangeEvent<HTMLInputElement>) => {
    if (!e.target.value) return
    setRange((r) => ({ ...r, [key]: e.target.value }))
    setPage(0)
  }

  return (
    <div className="grid gap-8">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-3xl font-semibold">Sales</h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Smart Picks orders paid from wallets. Days follow India time.
          </p>
        </div>
        <div className="flex flex-wrap items-end gap-3">
          <TenantPicker
            value={tenant}
            emptyLabel="All tenants"
            onChange={(t) => {
              setTenant(t)
              setPage(0)
            }}
          />
          <div className="grid gap-1.5">
            <Label htmlFor="sales-start">From</Label>
            <Input
              id="sales-start"
              type="date"
              value={range.start}
              max={range.end}
              onChange={setDate('start')}
            />
          </div>
          <div className="grid gap-1.5">
            <Label htmlFor="sales-end">To</Label>
            <Input
              id="sales-end"
              type="date"
              value={range.end}
              min={range.start}
              onChange={setDate('end')}
            />
          </div>
        </div>
      </header>

      <SalesAsk />

      {report.isError ? (
        <p role="alert" className="text-destructive">
          {report.error instanceof ApiError && report.error.code === 'invalid_range'
            ? report.error.message
            : 'Couldn’t load the sales report. Refresh the page to try again.'}
        </p>
      ) : report.data ? (
        <div className={cn('grid gap-8', report.isPlaceholderData && 'opacity-60')}>
          <Kpis report={report.data} />
          <section aria-labelledby="by-day" className="grid gap-3 rounded-lg border bg-card p-4">
            <h2 id="by-day" className="font-semibold">
              Revenue by day
            </h2>
            {report.data.kpis.orders === 0 ? (
              <p className="py-12 text-center text-muted-foreground">No sales in these dates.</p>
            ) : (
              <Suspense fallback={<div className="h-64" />}>
                <RevenueChart days={report.data.by_day} />
              </Suspense>
            )}
          </section>
          <TopSellers rows={report.data.by_recommendation} />
        </div>
      ) : null}

      <section aria-labelledby="orders" className="grid gap-3">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <h2 id="orders" className="text-xl font-semibold">
            Orders
          </h2>
          <div className="relative w-full sm:w-72">
            <Search className="absolute top-2.5 left-3 size-4 text-muted-foreground" aria-hidden />
            <Input
              type="search"
              aria-label="Search orders by reference, name or email"
              placeholder="Reference, name or email"
              className="pl-9"
              value={q}
              onChange={(e) => {
                setQ(e.target.value)
                setPage(0)
              }}
            />
          </div>
        </div>
        <div
          className={cn(
            'overflow-x-auto rounded-lg border bg-card',
            orders.isPlaceholderData && 'opacity-60',
          )}
        >
          <table className="w-full text-sm">
            <thead className="border-b text-left text-muted-foreground">
              <tr>
                <th scope="col" className="px-4 py-3 font-medium">
                  When
                </th>
                <th scope="col" className="px-4 py-3 font-medium">
                  Customer
                </th>
                <th scope="col" className="px-4 py-3 font-medium">
                  Reference
                </th>
                <th scope="col" className="px-4 py-3 text-right font-medium">
                  Items
                </th>
                <th scope="col" className="px-4 py-3 text-right font-medium">
                  Paid
                </th>
              </tr>
            </thead>
            <tbody className="divide-y">
              {orders.isError ? (
                <tr>
                  <td colSpan={5} className="px-4 py-8 text-center text-destructive">
                    Couldn’t load orders. Refresh the page to try again.
                  </td>
                </tr>
              ) : !orders.data ? null : orders.data.items.length === 0 ? (
                <tr>
                  <td colSpan={5} className="px-4 py-8 text-center text-muted-foreground">
                    {term ? `No orders match “${term}”.` : 'No orders in these dates.'}
                  </td>
                </tr>
              ) : (
                orders.data.items.map((o) => (
                  <tr key={o.order_id}>
                    <td className="px-4 py-3 whitespace-nowrap text-muted-foreground">
                      {formatDateTime(o.created_at)}
                    </td>
                    <td className="px-4 py-3">
                      <p className="font-medium">
                        {o.first_name} {o.last_name}
                      </p>
                      <p className="text-muted-foreground">{o.email}</p>
                    </td>
                    <td className="px-4 py-3">
                      <span className="num">{o.reference}</span>
                      {o.coupon_code ? (
                        <p className="text-muted-foreground">
                          Coupon <span className="font-mono">{o.coupon_code}</span>
                        </p>
                      ) : null}
                    </td>
                    <td className="num px-4 py-3 text-right">{o.items}</td>
                    <td className="num px-4 py-3 text-right font-medium whitespace-nowrap">
                      {formatMoney(o.total)}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
        <Pager
          page={page}
          total={orders.data?.total ?? 0}
          size={ADMIN_PAGE_SIZE}
          onPage={setPage}
        />
      </section>
    </div>
  )
}

function Kpis({ report: { kpis } }: { report: SalesReport }) {
  const tiles = [
    { label: 'Revenue', value: formatMoney(kpis.revenue) },
    { label: 'Orders', value: kpis.orders.toLocaleString('en-IN') },
    { label: 'Average order', value: formatMoney(kpis.average_order) },
    { label: 'Picks sold', value: kpis.items_sold.toLocaleString('en-IN') },
    { label: 'Customers', value: kpis.customers.toLocaleString('en-IN') },
    { label: 'Given as coupon discounts', value: formatMoney(kpis.coupon_discounts) },
  ]
  return (
    <dl className="grid grid-cols-2 gap-px overflow-hidden rounded-lg border bg-border sm:grid-cols-3 lg:grid-cols-6">
      {tiles.map((t) => (
        <div key={t.label} className="bg-card p-4">
          <dt className="text-sm text-muted-foreground">{t.label}</dt>
          <dd className="num mt-1 font-display text-2xl font-semibold">{t.value}</dd>
        </div>
      ))}
    </dl>
  )
}

function TopSellers({ rows }: { rows: SalesReport['by_recommendation'] }) {
  if (rows.length === 0) return null
  return (
    <section aria-labelledby="top" className="grid gap-3">
      <h2 id="top" className="text-xl font-semibold">
        Best sellers
      </h2>
      <div className="overflow-x-auto rounded-lg border bg-card">
        <table className="w-full text-sm">
          <thead className="border-b text-left text-muted-foreground">
            <tr>
              <th scope="col" className="px-4 py-3 font-medium">
                Pick
              </th>
              <th scope="col" className="px-4 py-3 text-right font-medium">
                Sold
              </th>
              <th scope="col" className="px-4 py-3 text-right font-medium">
                Revenue
              </th>
            </tr>
          </thead>
          <tbody className="divide-y">
            {rows.map((r) => (
              <tr key={r.recommendation_id}>
                <td className="px-4 py-3 font-medium">{r.title}</td>
                <td className="num px-4 py-3 text-right">{r.units}</td>
                <td className="num px-4 py-3 text-right whitespace-nowrap">
                  {formatMoney(r.revenue)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  )
}
