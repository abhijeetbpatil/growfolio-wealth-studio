import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { Link } from '@tanstack/react-router'
import { ArrowLeft } from 'lucide-react'
import { useState } from 'react'

import { Pager } from '@/components/shared/Pager'
import { formatDateTime, formatMoney } from '@/lib/format'
import { cn } from '@/lib/utils'

import { purchasesQuery } from '../hooks/useMarketplace'
import { ADMIN_PAGE_SIZE } from '../services/marketplace.api'

export function PurchasesPage() {
  const [page, setPage] = useState(0)
  const { data, isPlaceholderData } = useQuery({
    ...purchasesQuery(page),
    placeholderData: keepPreviousData,
  })
  if (!data) return null // filled by the route loader

  return (
    <div className="grid gap-8">
      <Link
        to="/marketplace"
        className="inline-flex w-fit items-center gap-1.5 text-sm text-muted-foreground hover:text-foreground"
      >
        <ArrowLeft className="size-4" aria-hidden />
        Smart Picks
      </Link>
      <header className="grid max-w-prose gap-2">
        <h1 className="text-3xl font-semibold sm:text-4xl">Your picks</h1>
        <p className="text-muted-foreground">
          Everything you’ve bought. The research stays open to you, even after a pick comes off
          sale.
        </p>
      </header>

      {data.items.length === 0 ? (
        <p className="max-w-prose rounded-lg border border-dashed p-6 text-muted-foreground">
          You haven’t bought any picks yet.{' '}
          <Link to="/marketplace" className="text-primary underline underline-offset-4">
            Browse Smart Picks
          </Link>
          .
        </p>
      ) : (
        <ul className={cn('grid gap-4', isPlaceholderData && 'opacity-60')}>
          {data.items.map((order) => (
            <li key={order.id} className="rounded-lg border bg-card">
              <div className="flex flex-wrap items-baseline justify-between gap-2 border-b px-5 py-3">
                <p className="text-sm text-muted-foreground">
                  Order <span className="num font-medium text-foreground">{order.reference}</span>,{' '}
                  {formatDateTime(order.created_at)}
                </p>
                <p className="text-sm">
                  {order.coupon_code ? (
                    <span className="text-muted-foreground">
                      {order.coupon_code} saved{' '}
                      <span className="num">{formatMoney(order.coupon_discount)}</span>.{' '}
                    </span>
                  ) : null}
                  Paid <span className="num font-semibold">{formatMoney(order.total)}</span>
                </p>
              </div>
              <ul className="divide-y">
                {order.items.map((item) => (
                  <li
                    key={item.recommendation_id}
                    className="flex items-center justify-between gap-3 px-5 py-3"
                  >
                    <Link
                      to="/marketplace/$id"
                      params={{ id: item.recommendation_id }}
                      className="font-medium text-primary underline-offset-4 hover:underline"
                    >
                      {item.title}
                    </Link>
                    <span className="num text-sm text-muted-foreground">
                      {formatMoney(item.paid)}
                    </span>
                  </li>
                ))}
              </ul>
            </li>
          ))}
        </ul>
      )}
      <Pager page={page} total={data.total} size={ADMIN_PAGE_SIZE} onPage={setPage} />
    </div>
  )
}
