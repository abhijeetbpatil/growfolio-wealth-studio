import { queryOptions, useQuery } from '@tanstack/react-query'
import { Link } from '@tanstack/react-router'
import type { ReactNode } from 'react'

import { listUsers } from '@/features/admin-users/services/admin-users.api'
import { can, useMe } from '@/features/auth/hooks/useSession'
import { adminPostsQuery } from '@/features/content/hooks/useContent'
import { salesQuery } from '@/features/marketplace/hooks/useSales'
import { adminSummaryQuery } from '@/features/wallet/hooks/useWallet'
import { isoDay } from '@/features/wealth/forms'
import { formatDateTime, formatMoney } from '@/lib/format'

import { formatCount, formatUsd } from '../format'
import { auditQuery, operationsQuery } from '../hooks/useAdminConsole'
import { Actor } from '../components/Actor'

// Only the total is needed, so ask for one row.
const userCountQuery = queryOptions({
  queryKey: ['admin', 'users', 'count'],
  queryFn: () => listUsers({ limit: 1, offset: 0 }),
})

function last30Days() {
  const end = new Date()
  const start = new Date(end.getFullYear(), end.getMonth(), end.getDate() - 29)
  return { start: isoDay(start), end: isoDay(end) }
}

/**
 * Admin landing page: one tile per area this admin can reach, each built from that area's own
 * endpoint, so a tenant admin and a super admin see the same tiles scoped by the API.
 */
export function AdminOverviewPage() {
  const me = useMe()
  const range = last30Days()
  const sales = useQuery({ ...salesQuery(range), enabled: can(me, 'sales.read') })
  const wallets = useQuery({ ...adminSummaryQuery(), enabled: can(me, 'wallet.manage') })
  const users = useQuery({ ...userCountQuery, enabled: can(me, 'users.read') })
  const posts = useQuery({
    ...adminPostsQuery({ status: 'published', page: 0 }),
    enabled: can(me, 'content.manage'),
  })
  const drafts = useQuery({
    ...adminPostsQuery({ status: 'draft', page: 0 }),
    enabled: can(me, 'content.manage'),
  })
  const ai = useQuery({ ...operationsQuery(30), enabled: can(me, 'ai.usage.read') })
  const audit = useQuery({ ...auditQuery({ page: 0 }, 8), enabled: can(me, 'audit.read') })

  return (
    <div className="grid gap-8">
      <header>
        <h1 className="text-3xl font-semibold">Admin</h1>
        <p className="mt-1 text-sm text-muted-foreground">
          The last 30 days at a glance. Open an area to change anything.
        </p>
      </header>

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        {can(me, 'sales.read') ? (
          <Tile to="/admin/sales" title="Sales" loading={sales.isPending} failed={sales.isError}>
            {sales.data ? (
              <Figure
                value={formatMoney(sales.data.kpis.revenue)}
                note={`${formatCount(sales.data.kpis.orders)} orders from ${formatCount(sales.data.kpis.customers)} customers`}
              />
            ) : null}
          </Tile>
        ) : null}
        {can(me, 'wallet.manage') ? (
          <Tile
            to="/admin/wallets"
            title="Wallets"
            loading={wallets.isPending}
            failed={wallets.isError}
          >
            {wallets.data ? (
              <Figure
                value={formatMoney(wallets.data.total_balance)}
                note={`held across ${formatCount(wallets.data.funded_wallets)} funded wallets`}
              />
            ) : null}
          </Tile>
        ) : null}
        {can(me, 'users.read') ? (
          <Tile to="/admin/users" title="Users" loading={users.isPending} failed={users.isError}>
            {users.data ? (
              <Figure value={formatCount(users.data.total)} note="accounts, all time" />
            ) : null}
          </Tile>
        ) : null}
        {can(me, 'content.manage') ? (
          <Tile to="/admin/blog" title="Blog" loading={posts.isPending} failed={posts.isError}>
            {posts.data ? (
              <Figure
                value={formatCount(posts.data.total)}
                note={`published, ${formatCount(drafts.data?.total ?? 0)} in drafts`}
              />
            ) : null}
          </Tile>
        ) : null}
        {can(me, 'ai.usage.read') ? (
          <Tile to="/admin/ai" title="AI operations" loading={ai.isPending} failed={ai.isError}>
            {ai.data ? (
              <Figure
                value={formatCount(ai.data.features.reduce((n, f) => n + f.calls, 0))}
                note={`calls in 30 days, about ${formatUsd(ai.data.cost_usd)}`}
              />
            ) : null}
          </Tile>
        ) : null}
        {can(me, 'content.manage') ? (
          <Tile to="/admin/faqs" title="Help questions">
            <p className="text-muted-foreground">Edit what people see on the Help page.</p>
          </Tile>
        ) : null}
      </div>

      {can(me, 'audit.read') ? (
        <section aria-labelledby="recent" className="grid gap-3">
          <div className="flex items-baseline justify-between gap-3">
            <h2 id="recent" className="text-xl font-semibold">
              Recent activity
            </h2>
            <Link
              to="/admin/audit"
              className="text-sm font-medium text-primary underline-offset-4 hover:underline"
            >
              Open the audit log
            </Link>
          </div>
          {audit.isError ? (
            <p className="text-destructive">Couldn’t load recent activity.</p>
          ) : (
            <ul className="divide-y rounded-lg border bg-card text-sm">
              {audit.data?.items.length === 0 ? (
                <li className="px-4 py-6 text-center text-muted-foreground">No activity yet.</li>
              ) : (
                audit.data?.items.map((r) => (
                  <li key={r.id} className="grid gap-1 px-4 py-3 sm:grid-cols-[12rem_14rem_1fr]">
                    <span className="num text-muted-foreground">
                      {formatDateTime(r.created_at)}
                    </span>
                    <span className="font-mono text-xs leading-5">{r.action}</span>
                    <span>
                      <Actor row={r} />
                    </span>
                  </li>
                ))
              )}
            </ul>
          )}
        </section>
      ) : null}
    </div>
  )
}

function Tile({
  to,
  title,
  loading,
  failed,
  children,
}: {
  to: string
  title: string
  loading?: boolean
  failed?: boolean
  children: ReactNode
}) {
  return (
    <Link
      to={to}
      className="group grid content-start gap-2 rounded-lg border bg-card p-5 transition-colors hover:border-primary focus-visible:border-primary"
    >
      <h2 className="font-semibold group-hover:underline">{title}</h2>
      {failed ? (
        <p className="text-destructive">Couldn’t load this.</p>
      ) : loading ? (
        <p className="text-muted-foreground">Loading…</p>
      ) : (
        children
      )}
    </Link>
  )
}

function Figure({ value, note }: { value: string; note: string }) {
  return (
    <p>
      <span className="num block font-display text-3xl font-semibold">{value}</span>
      <span className="text-sm text-muted-foreground">{note}</span>
    </p>
  )
}
