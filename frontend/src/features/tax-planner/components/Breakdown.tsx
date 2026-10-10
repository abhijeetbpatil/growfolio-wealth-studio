import type { ReactNode } from 'react'

import { formatINR } from '@/lib/format'
import { cn } from '@/lib/utils'

import type { Line, RegimeResult, TaxReport } from '../types'

const HRA_LIMIT: Record<string, string> = {
  received: 'the HRA you received',
  rent: 'rent paid over 10% of basic',
  basic_share: 'the share of basic pay allowed for your city',
}

/** Lines from both regimes, matched by key, in the order they first appear. */
function rows(a: Line[], b: Line[]) {
  const out = new Map<string, { key: string; label: string; new?: string; old?: string }>()
  for (const [col, lines] of [
    ['new', a],
    ['old', b],
  ] as const)
    for (const l of lines) {
      const row = out.get(l.key) ?? { key: l.key, label: l.label }
      row[col] = l.amount
      out.set(l.key, row)
    }
  return [...out.values()]
}

/** Signed amounts (rebates, reliefs) keep a real minus sign so they read as reductions. */
const money = (v: string | undefined) =>
  v === undefined ? '—' : v.startsWith('-') ? `−${formatINR(v.slice(1))}` : formatINR(v)

/** How each regime gets from income to tax, line by line. */
export function Breakdown({ report }: { report: TaxReport }) {
  const { new: n, old: o } = report
  const hra = o.hra
  return (
    <section aria-labelledby="tax-breakdown" className="grid gap-4">
      <h2 id="tax-breakdown" className="text-lg font-semibold">
        How it adds up
      </h2>
      <div className="overflow-x-auto rounded-lg border bg-card">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b text-left text-muted-foreground">
              <th scope="col" className="px-3 py-3 font-medium sm:px-4">
                <span className="sr-only">Item</span>
              </th>
              <th scope="col" className="px-3 py-3 text-right font-medium sm:px-4">
                New
              </th>
              <th scope="col" className="px-3 py-3 text-right font-medium sm:px-4">
                Old
              </th>
            </tr>
          </thead>
          <Group title="Income" lines={rows(n.income, o.income)} />
          <Total label="Gross total income" n={n.gross_total_income} o={o.gross_total_income} />
          <Group title="Deductions" lines={rows(n.deductions, o.deductions)} />
          <Total label="Taxable income" n={n.total_income} o={o.total_income} />
          <Group title="Tax" lines={rows(n.tax, o.tax)} />
          <Total label="Tax for the year" n={n.total_tax} o={o.total_tax} strong />
        </table>
      </div>

      {hra ? (
        <p className="max-w-prose text-sm">
          <span className="num font-medium">{formatINR(hra.exempt)}</span> of your{' '}
          <span className="num">{formatINR(hra.received)}</span> HRA is tax-free in the old regime,
          limited by {HRA_LIMIT[hra.limited_by] ?? hra.limited_by}. The new regime taxes all of it.
        </p>
      ) : null}
      <Notes regime={n} title="New regime" />
      <Notes regime={o} title="Old regime" />
    </section>
  )
}

function Group({ title, lines }: { title: string; lines: ReturnType<typeof rows> }) {
  if (!lines.length) return null
  return (
    <tbody className="border-b">
      <tr>
        <th scope="rowgroup" colSpan={3} className="px-3 pt-3 pb-1 text-left font-semibold sm:px-4">
          {title}
        </th>
      </tr>
      {lines.map((l) => (
        <tr key={l.key}>
          <th
            scope="row"
            className="px-3 py-1.5 text-left font-normal text-muted-foreground sm:px-4"
          >
            {l.label}
          </th>
          <Cell>{money(l.new)}</Cell>
          <Cell>{money(l.old)}</Cell>
        </tr>
      ))}
      <tr aria-hidden>
        <td colSpan={3} className="pb-2" />
      </tr>
    </tbody>
  )
}

function Total({ label, n, o, strong }: { label: string; n: string; o: string; strong?: boolean }) {
  return (
    <tbody className={cn('border-b last:border-b-0', strong && 'bg-muted/50')}>
      <tr className={cn(strong ? 'text-base font-semibold' : 'font-medium')}>
        <th scope="row" className="px-3 py-3 text-left sm:px-4">
          {label}
        </th>
        <Cell>{formatINR(n)}</Cell>
        <Cell>{formatINR(o)}</Cell>
      </tr>
    </tbody>
  )
}

const Cell = ({ children }: { children: ReactNode }) => (
  <td className="num px-3 py-1.5 text-right whitespace-nowrap sm:px-4">{children}</td>
)

function Notes({ regime, title }: { regime: RegimeResult; title: string }) {
  if (!regime.notes.length) return null
  return (
    <div className="grid max-w-prose gap-1 text-sm text-muted-foreground">
      <p className="font-medium text-foreground">{title}</p>
      <ul className="list-disc pl-5">
        {regime.notes.map((note) => (
          <li key={note}>{note}</li>
        ))}
      </ul>
    </div>
  )
}
