import { Link } from '@tanstack/react-router'
import { Plus } from 'lucide-react'
import { lazy, Suspense, useState, type ReactNode } from 'react'

import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { formatINR } from '@/lib/format'
import { cn } from '@/lib/utils'
import { ExplainPanel } from '@/features/ai/components/ExplainPanel'
import { Nudges } from '@/features/inbox/components/Nudges'
import { usePageSubject } from '@/features/ai/hooks/usePageSubject'

import { EntitySheet } from '../components/EntitySheet'
import { Stat, StatRow } from '../components/Figures'
import { ItemForm } from '../components/ItemForm'
import { RowActions } from '../components/RowActions'
import { formatPct } from '../format'
import { useDeleteItem, useHistory, useNetWorth } from '../hooks/useWealth'
import { CATEGORY_LABEL } from '../labels'
import type { ItemKind, NetWorthItem } from '../types'

const TrendChart = lazy(() => import('../components/TrendChart'))

type Editing = { kind: ItemKind; item?: NetWorthItem } | null

export function NetWorthPage() {
  const nw = useNetWorth()
  const history = useHistory()
  usePageSubject({ kind: 'net_worth' }, 'your net worth')
  const [editing, setEditing] = useState<Editing>(null)
  const negative = nw.net_worth.startsWith('-')
  const assets = nw.items.filter((i) => i.kind === 'asset')
  const debts = nw.items.filter((i) => i.kind === 'liability')
  const close = () => setEditing(null)

  return (
    <div className="grid gap-10">
      <header className="grid gap-2">
        <h1 className="text-3xl font-semibold sm:text-4xl">Net worth</h1>
        <p className="max-w-prose text-muted-foreground">
          Everything you own minus everything you owe. Update values whenever they change; your
          investments come in from the portfolio automatically.
        </p>
      </header>

      <Nudges area="net_worth" />

      <ExplainPanel subject={{ kind: 'net_worth' }} what="my net worth" />

      <section aria-labelledby="nw-total" className="grid gap-5">
        <h2 id="nw-total" className="sr-only">
          Your net worth today
        </h2>
        <p
          className={cn(
            'num font-display text-5xl font-semibold tracking-tight sm:text-6xl',
            negative && 'text-loss',
          )}
        >
          {/* A true minus sign, read out as words. */}
          {negative ? (
            <>
              <span aria-hidden>−</span>
              <span className="sr-only">minus </span>
            </>
          ) : null}
          {formatINR(nw.net_worth.replace(/^-/, ''))}
        </p>
        <StatRow>
          <Stat label="What you own">{formatINR(nw.assets)}</Stat>
          <Stat label="What you owe">{formatINR(nw.liabilities)}</Stat>
          <Stat
            label="Debt to assets"
            hint={nw.debt_ratio_pct === null ? 'Add an asset to see this' : 'Under 40% is healthy'}
          >
            {formatPct(nw.debt_ratio_pct)}
          </Stat>
        </StatRow>
      </section>

      <section aria-labelledby="nw-trend" className="grid gap-4 rounded-lg border bg-card p-5">
        <h2 id="nw-trend" className="text-lg font-semibold">
          Over the past year
        </h2>
        {history.length >= 2 ? (
          <Suspense fallback={<Skeleton className="h-56 w-full" />}>
            <TrendChart points={history} />
          </Suspense>
        ) : (
          <p className="text-muted-foreground">
            Your trend starts here. A point is saved each day you update your assets, debts or
            holdings.
          </p>
        )}
      </section>

      <div className="grid gap-8 lg:grid-cols-2">
        <Column
          title="What you own"
          total={nw.assets}
          addLabel="Add an asset"
          onAdd={() => setEditing({ kind: 'asset' })}
          empty="Add your bank balances, property, gold and anything else of value."
          items={assets}
          onEdit={(item) => setEditing({ kind: 'asset', item })}
          linked={
            Number(nw.portfolio_value) > 0 ? (
              <li className="flex items-center gap-3 py-2 pr-2 pl-5">
                <div className="grid min-w-0 flex-1 gap-0.5">
                  <Link
                    to="/portfolio"
                    className="truncate font-medium underline-offset-4 hover:underline"
                  >
                    Tracked investments
                  </Link>
                  <span className="text-sm text-muted-foreground">From your portfolio</span>
                </div>
                <span className="num font-medium">{formatINR(nw.portfolio_value)}</span>
                {/* Keeps amounts aligned with the rows that have actions. */}
                <span className="h-9 w-[4.75rem] shrink-0" aria-hidden />
              </li>
            ) : null
          }
        />
        <Column
          title="What you owe"
          total={nw.liabilities}
          addLabel="Add a debt"
          onAdd={() => setEditing({ kind: 'liability' })}
          empty="No debts recorded. Add loans and card dues to see your true position."
          items={debts}
          onEdit={(item) => setEditing({ kind: 'liability', item })}
        />
      </div>

      <EntitySheet
        open={editing !== null}
        onClose={close}
        title={
          editing?.item
            ? `Edit ${editing.item.name}`
            : editing?.kind === 'liability'
              ? 'Add a debt'
              : 'Add an asset'
        }
      >
        {editing ? (
          <ItemForm
            key={editing.item?.id ?? editing.kind}
            kind={editing.kind}
            item={editing.item}
            onDone={close}
          />
        ) : null}
      </EntitySheet>
    </div>
  )
}

function Column({
  title,
  total,
  addLabel,
  onAdd,
  empty,
  items,
  onEdit,
  linked,
}: {
  title: string
  total: string
  addLabel: string
  onAdd: () => void
  empty: string
  items: NetWorthItem[]
  onEdit: (item: NetWorthItem) => void
  linked?: ReactNode
}) {
  const remove = useDeleteItem()
  const hasRows = items.length > 0 || linked
  return (
    <section className="grid content-start gap-3">
      <div className="flex items-center justify-between gap-3">
        <h2 className="text-lg font-semibold">
          {title} <span className="num font-normal text-muted-foreground">{formatINR(total)}</span>
        </h2>
        <Button variant="outline" size="sm" onClick={onAdd}>
          <Plus aria-hidden />
          {addLabel}
        </Button>
      </div>
      {hasRows ? (
        <ul className="divide-y rounded-lg border bg-card">
          {linked}
          {items.map((item) => (
            <li key={item.id} className="flex items-center gap-3 py-2 pr-2 pl-5">
              <div className="grid min-w-0 flex-1 gap-0.5">
                <span className="truncate font-medium">{item.name}</span>
                <span className="truncate text-sm text-muted-foreground">
                  {CATEGORY_LABEL[item.category]}
                </span>
              </div>
              <span className="num font-medium">{formatINR(item.amount)}</span>
              <RowActions
                name={item.name}
                onEdit={() => onEdit(item)}
                onDelete={() => remove.mutate({ id: item.id, name: item.name })}
                deleting={remove.isPending && remove.variables.id === item.id}
              />
            </li>
          ))}
        </ul>
      ) : (
        <p className="rounded-lg border border-dashed p-5 text-muted-foreground">{empty}</p>
      )}
    </section>
  )
}
