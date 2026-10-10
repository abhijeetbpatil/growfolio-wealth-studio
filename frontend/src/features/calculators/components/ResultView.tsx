import { Info } from 'lucide-react'
import { lazy, Suspense } from 'react'

import { Skeleton } from '@/components/ui/skeleton'
import { cn } from '@/lib/utils'

import { formatCell, formatValue } from '../format'
import type { CalcResult, ResultTable } from '../types'

// recharts is the heaviest dependency on the page; load it alongside the first result.
const ResultChart = lazy(() => import('./ResultChart'))

export function ResultView({ result, stale = false }: { result: CalcResult; stale?: boolean }) {
  const lead = result.metrics.filter((m) => m.emphasis)
  const rest = result.metrics.filter((m) => !m.emphasis)

  return (
    <div className={cn('grid gap-8 transition-opacity', stale && 'opacity-60')} aria-busy={stale}>
      <div className="grid gap-6">
        {lead.map((m) => (
          <div key={m.key} aria-live="polite" aria-atomic>
            <p className="text-sm text-muted-foreground">{m.label}</p>
            <p className="num mt-1 font-display text-4xl font-semibold text-primary sm:text-5xl">
              {formatValue(m.value, m.kind)}
            </p>
          </div>
        ))}
        {rest.length > 0 ? (
          <dl className="grid grid-cols-[repeat(auto-fill,minmax(10rem,1fr))] gap-x-6 gap-y-4 border-t pt-5">
            {rest.map((m) => (
              <div key={m.key}>
                <dt className="text-sm text-muted-foreground">{m.label}</dt>
                <dd className="num mt-0.5 text-lg font-semibold">{formatValue(m.value, m.kind)}</dd>
              </div>
            ))}
          </dl>
        ) : null}
      </div>

      {result.tables.map((t) =>
        t.chart === 'none' ? (
          <section key={t.key} className="grid gap-3">
            <h3 className="font-semibold">{t.title}</h3>
            <DataTable table={t} />
          </section>
        ) : (
          <section key={t.key} className="grid gap-4">
            <h3 className="font-semibold">{t.title}</h3>
            <Suspense fallback={<Skeleton className="h-72 w-full" />}>
              <ResultChart table={t} />
            </Suspense>
            <details className="group">
              <summary className="cursor-pointer text-sm font-medium text-primary underline-offset-4 hover:underline">
                <span className="group-open:hidden">Show the table</span>
                <span className="hidden group-open:inline">Hide the table</span>
              </summary>
              <div className="mt-3">
                <DataTable table={t} />
              </div>
            </details>
          </section>
        ),
      )}

      {result.notes.length > 0 ? (
        <ul className="grid gap-2 rounded-lg bg-muted/60 p-4 text-sm">
          {result.notes.map((n) => (
            <li key={n} className="flex gap-2.5">
              <Info className="mt-0.5 size-4 shrink-0 text-muted-foreground" aria-hidden />
              <span>{n}</span>
            </li>
          ))}
        </ul>
      ) : null}
    </div>
  )
}

function DataTable({ table }: { table: ResultTable }) {
  return (
    <div className="max-h-96 overflow-auto rounded-lg border">
      <table className="num w-full text-sm">
        <caption className="sr-only">{table.title}</caption>
        <thead className="sticky top-0 bg-muted">
          <tr>
            {table.columns.map((c) => (
              <th
                key={c.key}
                scope="col"
                className={cn(
                  'px-3 py-2 font-medium whitespace-nowrap',
                  c.kind === 'text' ? 'text-left' : 'text-right',
                )}
              >
                {c.label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y">
          {table.rows.map((r, i) => (
            <tr key={i}>
              {table.columns.map((c) => (
                <td
                  key={c.key}
                  className={cn(
                    'px-3 py-1.5 whitespace-nowrap',
                    c.kind === 'text' ? 'text-left' : 'text-right',
                  )}
                >
                  {formatCell(r[c.key] ?? '', c.kind)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
