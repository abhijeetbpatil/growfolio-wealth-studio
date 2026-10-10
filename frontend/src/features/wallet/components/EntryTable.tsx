import { ArrowDownLeft, ArrowUpRight } from 'lucide-react'

import { NativeSelect } from '@/components/shared/NativeSelect'
import { Pager } from '@/components/shared/Pager'
import { formatDateTime, formatMoney } from '@/lib/format'
import { cn } from '@/lib/utils'

import { KIND_LABEL } from '../labels'
import { PAGE_SIZE } from '../services/wallet.api'
import type { EntryKind, EntryPage } from '../types'

const KIND_OPTIONS = (Object.keys(KIND_LABEL) as EntryKind[]).map((k) => ({
  value: k,
  label: KIND_LABEL[k],
}))

type Props = {
  data: EntryPage | undefined
  stale: boolean
  kind: EntryKind | undefined
  onKind: (kind: EntryKind | undefined) => void
  page: number
  onPage: (page: number) => void
}

/** The ledger, newest first. Amounts carry a sign and an arrow, not just a colour. */
export function EntryTable({ data, stale, kind, onKind, page, onPage }: Props) {
  return (
    <section aria-labelledby="entries" className="grid gap-3">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <h2 id="entries" className="text-lg font-semibold">
          Statement
        </h2>
        <div className="w-full sm:w-56">
          <NativeSelect
            label="Show"
            emptyLabel="Everything"
            options={KIND_OPTIONS}
            value={kind ?? ''}
            onChange={(e) => onKind((e.target.value || undefined) as EntryKind | undefined)}
          />
        </div>
      </div>
      <div className={cn('overflow-x-auto rounded-lg border bg-card', stale && 'opacity-60')}>
        <table className="w-full text-sm">
          <thead className="border-b text-left text-muted-foreground">
            <tr>
              <th scope="col" className="px-4 py-3 font-medium">
                Date
              </th>
              <th scope="col" className="px-4 py-3 font-medium">
                Details
              </th>
              <th scope="col" className="px-4 py-3 text-right font-medium">
                Amount
              </th>
              <th scope="col" className="px-4 py-3 text-right font-medium">
                Balance
              </th>
            </tr>
          </thead>
          <tbody className="divide-y">
            {!data ? null : data.items.length === 0 ? (
              <tr>
                <td colSpan={4} className="px-4 py-8 text-center text-muted-foreground">
                  {kind ? 'No entries of this kind yet.' : 'No money has moved in this wallet yet.'}
                </td>
              </tr>
            ) : (
              data.items.map((e) => {
                const credit = !e.amount.startsWith('-')
                const Icon = credit ? ArrowDownLeft : ArrowUpRight
                return (
                  <tr key={e.id}>
                    <td className="px-4 py-3 whitespace-nowrap text-muted-foreground">
                      {formatDateTime(e.created_at)}
                    </td>
                    <td className="px-4 py-3">
                      <p className="font-medium">{e.description}</p>
                      <p className="text-muted-foreground">
                        {KIND_LABEL[e.kind as EntryKind] ?? e.kind}, ref{' '}
                        <span className="num">{e.reference}</span>
                      </p>
                    </td>
                    <td
                      className={cn(
                        'num px-4 py-3 text-right font-medium whitespace-nowrap',
                        credit ? 'text-gain' : 'text-loss',
                      )}
                    >
                      <Icon className="mr-1 inline size-3.5" aria-hidden />
                      {credit ? '+' : '−'}
                      {formatMoney(e.amount.replace('-', ''))}
                    </td>
                    <td className="num px-4 py-3 text-right whitespace-nowrap">
                      {formatMoney(e.balance_after)}
                    </td>
                  </tr>
                )
              })
            )}
          </tbody>
        </table>
      </div>
      <Pager page={page} total={data?.total ?? 0} size={PAGE_SIZE} onPage={onPage} />
    </section>
  )
}
