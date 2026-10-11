import { CircleCheck, Info, Plus, TriangleAlert } from 'lucide-react'
import { useState } from 'react'

import { Button } from '@/components/ui/button'
import { formatINR } from '@/lib/format'
import { cn } from '@/lib/utils'
import { ExplainPanel } from '@/features/ai/components/ExplainPanel'
import { Nudges } from '@/features/inbox/components/Nudges'
import { usePageSubject } from '@/features/ai/hooks/usePageSubject'

import { EntitySheet } from '../components/EntitySheet'
import { Change, Stat, StatRow } from '../components/Figures'
import { HoldingForm } from '../components/HoldingForm'
import { ProportionBar } from '../components/ProportionBar'
import { RowActions } from '../components/RowActions'
import { formatDate, formatPct } from '../format'
import { useDeleteHolding, usePortfolio } from '../hooks/useWealth'
import { ASSET_TYPE_LABEL } from '../labels'
import type { Holding, Insight } from '../types'

const TONE = {
  good: { icon: CircleCheck, className: 'text-gain' },
  info: { icon: Info, className: 'text-muted-foreground' },
  warning: { icon: TriangleAlert, className: 'text-loss' },
} satisfies Record<Insight['tone'], unknown>

export function PortfolioPage() {
  usePageSubject({ kind: 'portfolio' }, 'your portfolio')
  const p = usePortfolio()
  const remove = useDeleteHolding()
  const [editing, setEditing] = useState<Holding | 'new' | null>(null)
  const close = () => setEditing(null)
  const empty = p.holdings.length === 0

  return (
    <div className="grid gap-10">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div className="grid max-w-prose gap-2">
          <h1 className="text-3xl font-semibold sm:text-4xl">Portfolio</h1>
          <p className="text-muted-foreground">
            Your investments in one place, with returns worked out for the time you’ve held each
            one.
          </p>
        </div>
        <Button onClick={() => setEditing('new')}>
          <Plus aria-hidden />
          Add a holding
        </Button>
      </header>

      <Nudges area="portfolio" />

      <ExplainPanel subject={{ kind: 'portfolio' }} what="my portfolio" />

      {empty ? (
        <p className="max-w-prose rounded-lg border border-dashed p-6 text-muted-foreground">
          Add your mutual funds, stocks, deposits and other investments with what you put in and
          what they’re worth now. Their total also counts towards your net worth.
        </p>
      ) : (
        <>
          <StatRow>
            <Stat label="Worth now">{formatINR(p.current_value)}</Stat>
            <Stat label="You put in">{formatINR(p.invested)}</Stat>
            <Stat label="Gain or loss">
              <Change value={p.gain} pct={p.gain_pct} />
            </Stat>
            <Stat
              label="Yearly return (XIRR)"
              hint={p.xirr_pct === null ? 'Shown once a holding is a year old' : undefined}
            >
              {formatPct(p.xirr_pct)}
            </Stat>
          </StatRow>

          <div className="grid gap-8 lg:grid-cols-[3fr_2fr]">
            <section
              aria-labelledby="pf-mix"
              className="grid content-start gap-4 rounded-lg border bg-card p-5"
            >
              <h2 id="pf-mix" className="text-lg font-semibold">
                How it’s spread
              </h2>
              <ProportionBar
                label="Share of portfolio by asset type"
                segments={p.allocation.map((a) => ({
                  key: a.asset_type,
                  label: ASSET_TYPE_LABEL[a.asset_type],
                  value: Number(a.value),
                }))}
              />
            </section>

            <section aria-labelledby="pf-notes" className="grid content-start gap-4">
              <h2 id="pf-notes" className="text-lg font-semibold">
                Worth a look
              </h2>
              <ul className="grid gap-4">
                {p.insights.map((i) => {
                  const { icon: Icon, className } = TONE[i.tone]
                  return (
                    <li key={i.key} className="flex gap-3">
                      <Icon className={cn('mt-0.5 size-5 shrink-0', className)} aria-hidden />
                      <div className="grid gap-0.5">
                        <p className="font-medium">{i.title}</p>
                        <p className="text-sm text-muted-foreground">{i.message}</p>
                      </div>
                    </li>
                  )
                })}
              </ul>
            </section>
          </div>

          <section aria-labelledby="pf-holdings" className="grid gap-3">
            <h2 id="pf-holdings" className="text-lg font-semibold">
              Holdings
            </h2>
            <ul className="divide-y rounded-lg border bg-card">
              {p.holdings.map((h) => (
                <li key={h.id} className="flex items-center gap-3 py-3 pr-2 pl-5">
                  <div className="grid min-w-0 flex-1 gap-0.5">
                    <span className="truncate font-medium">{h.name}</span>
                    <span className="truncate text-sm text-muted-foreground">
                      {ASSET_TYPE_LABEL[h.asset_type]}
                      {h.platform ? `, ${h.platform}` : ''}, since {formatDate(h.purchase_date)}
                    </span>
                  </div>
                  <div className="grid justify-items-end gap-0.5 text-right">
                    <span className="num font-medium">{formatINR(h.current_value)}</span>
                    <Change value={h.gain} pct={h.gain_pct} className="text-sm" />
                    {h.cagr_pct !== null ? (
                      <span className="num text-xs text-muted-foreground">
                        {formatPct(h.cagr_pct)} a year
                      </span>
                    ) : null}
                  </div>
                  <RowActions
                    name={h.name}
                    onEdit={() => setEditing(h)}
                    onDelete={() => remove.mutate({ id: h.id, name: h.name })}
                    deleting={remove.isPending && remove.variables.id === h.id}
                  />
                </li>
              ))}
            </ul>
          </section>
        </>
      )}

      <EntitySheet
        open={editing !== null}
        onClose={close}
        title={editing && editing !== 'new' ? `Edit ${editing.name}` : 'Add a holding'}
        description="Update the current value whenever you check it; returns follow."
      >
        {editing ? (
          <HoldingForm
            key={editing === 'new' ? 'new' : editing.id}
            holding={editing === 'new' ? undefined : editing}
            onDone={close}
          />
        ) : null}
      </EntitySheet>
    </div>
  )
}
