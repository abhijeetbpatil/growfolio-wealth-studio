import { Link } from '@tanstack/react-router'
import { CircleAlert, CircleCheck, CircleHelp, CircleMinus } from 'lucide-react'
import type { ReactNode } from 'react'

import { Change } from '@/features/wealth/components/Figures'
import { formatDate, formatPct } from '@/features/wealth/format'
import { formatINR } from '@/lib/format'
import { cn } from '@/lib/utils'

import type { CoverLine, Dashboard } from '../types'

type To = '/net-worth' | '/profile' | '/portfolio' | '/goals' | '/insurance' | '/tax'

/** A whole-tile link: heading, one lead figure, then supporting lines. */
function Tile({ to, title, children }: { to: To; title: string; children: ReactNode }) {
  return (
    <Link
      to={to}
      className="grid content-start gap-3 rounded-lg border bg-card p-5 transition-colors hover:border-primary/50 focus-visible:ring-[3px] focus-visible:ring-ring/50 focus-visible:outline-none"
    >
      <h3 className="text-sm font-medium text-muted-foreground">{title}</h3>
      {children}
    </Link>
  )
}

const Lead = ({ children }: { children: ReactNode }) => (
  <p className="num font-display text-3xl font-semibold">{children}</p>
)
const Line = ({ children }: { children: ReactNode }) => (
  <p className="text-sm text-muted-foreground">{children}</p>
)

const COVER = {
  adequate: { icon: CircleCheck, className: 'text-gain', text: () => 'Enough cover' },
  gap: {
    icon: CircleAlert,
    className: 'text-loss',
    text: (c: CoverLine) => `Short by ${formatINR(c.gap)}`,
  },
  none: { icon: CircleMinus, className: 'text-loss', text: () => 'No cover' },
  no_target: { icon: CircleHelp, className: '', text: () => 'Add your income to check' },
} satisfies Record<CoverLine['status'], unknown>

export function OverviewTiles({ data }: { data: Dashboard }) {
  const { net_worth: nw, cash_flow: cf, portfolio: pf, goals, insurance, tax } = data
  const short = cf.monthly_surplus?.startsWith('-')

  return (
    <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
      <Tile to="/net-worth" title="Net worth">
        <Lead>{formatINR(nw.net_worth)}</Lead>
        {nw.change !== null && nw.change_since ? (
          <p className="text-sm">
            <Change value={nw.change} /> since {formatDate(nw.change_since)}
          </p>
        ) : null}
        <Line>
          You own {formatINR(nw.assets)} and owe {formatINR(nw.liabilities)}.
        </Line>
      </Tile>

      <Tile to="/profile" title="Each month">
        {cf.monthly_surplus === null ? (
          <Line>Add your income and expenses to see what you can save.</Line>
        ) : (
          <>
            <Lead>
              <span className={short ? 'text-loss' : undefined}>
                {short ? '−' : ''}
                {formatINR(cf.monthly_surplus.replace(/^-/, ''))}
              </span>
            </Lead>
            <Line>
              {short ? 'More going out than coming in' : 'Left to save or invest'}
              {cf.savings_rate_pct !== null && !short
                ? `, ${formatPct(cf.savings_rate_pct)} of your income`
                : ''}
              .
            </Line>
          </>
        )}
        {cf.emergency_months !== null ? (
          <Line>Cash covers {cf.emergency_months} months of expenses.</Line>
        ) : null}
      </Tile>

      <Tile to="/portfolio" title="Investments">
        {pf.holdings === 0 ? (
          <Line>Add what you’ve invested in to track gains and returns.</Line>
        ) : (
          <>
            <Lead>{formatINR(pf.current_value)}</Lead>
            <p className="text-sm">
              <Change value={pf.gain} pct={pf.gain_pct} /> on {formatINR(pf.invested)} invested
            </p>
            {pf.xirr_pct !== null ? (
              <Line>Growing {formatPct(pf.xirr_pct)} a year (XIRR).</Line>
            ) : null}
          </>
        )}
      </Tile>

      <Tile to="/goals" title="Goals">
        {goals.total === 0 ? (
          <Line>Set a goal to see whether your savings will get you there.</Line>
        ) : (
          <>
            <Lead>
              {goals.on_track} of {goals.total}
            </Lead>
            <Line>{goals.total === 1 ? 'goal is' : 'goals are'} on track or reached.</Line>
            <ul className="grid gap-2">
              {goals.top.map((g) => {
                const pct = Math.min(Number(g.progress_pct), 100)
                const late = g.status === 'behind' || g.status === 'overdue'
                return (
                  <li key={g.id} className="grid gap-1 text-sm">
                    <span className="flex justify-between gap-2">
                      <span className="truncate">
                        {g.name}
                        {late ? <span className="text-loss"> (behind)</span> : null}
                      </span>
                      <span className="num text-muted-foreground">{formatPct(g.progress_pct)}</span>
                    </span>
                    <span className="h-1.5 overflow-hidden rounded-full bg-muted" aria-hidden>
                      <span
                        className={cn('block h-full', late ? 'bg-loss' : 'bg-primary')}
                        style={{ width: `${pct}%` }}
                      />
                    </span>
                  </li>
                )
              })}
            </ul>
          </>
        )}
      </Tile>

      <Tile to="/insurance" title="Insurance">
        <ul className="grid gap-2">
          {insurance.cover.map((c) => {
            const s = COVER[c.status]
            return (
              <li key={c.policy_type} className="flex items-center gap-2">
                <s.icon className={cn('size-4 shrink-0', s.className)} aria-hidden />
                <span className="font-medium capitalize">{c.policy_type}</span>
                <span className="num text-sm text-muted-foreground">{s.text(c)}</span>
              </li>
            )
          })}
        </ul>
        {insurance.renewals_due > 0 ? (
          <p className="text-sm font-medium text-loss">
            {insurance.renewals_due}{' '}
            {insurance.renewals_due === 1 ? 'policy needs' : 'policies need'} renewing
          </p>
        ) : null}
        {insurance.policies > 0 ? (
          <Line>{formatINR(insurance.annual_premium)} a year in premiums.</Line>
        ) : null}
      </Tile>

      <Tile to="/tax" title={`Income tax, ${tax.label}`}>
        <Lead>{formatINR(tax.total_tax)}</Lead>
        <Line>
          {tax.saved ? 'From your saved plan' : 'Estimated from your profile'}, {tax.regime} regime.
        </Line>
        {Number(tax.best_saving) > 0 ? (
          <p className="num text-sm font-medium text-gain">
            You could pay {formatINR(tax.best_saving)} less.
          </p>
        ) : null}
      </Tile>
    </div>
  )
}
