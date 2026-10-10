import { Link } from '@tanstack/react-router'

import { formatDate } from '@/features/wealth/format'
import { formatINR } from '@/lib/format'

import { CATEGORY_LABEL } from '../labels'
import type { Pick } from '../types'
import { CartButton } from './CartButton'
import { PriceTag } from './PriceTag'

/** One pick in the catalogue: what it is, the plan in three numbers, and the price of the full research. */
export function PickCard({ pick }: { pick: Pick }) {
  return (
    <li className="flex flex-col gap-4 rounded-lg border bg-card p-5">
      <div className="grid gap-1.5">
        <p className="text-sm text-muted-foreground">
          {pick.type_name}, {CATEGORY_LABEL[pick.category].toLowerCase()}
        </p>
        <h3 className="text-lg leading-snug font-semibold">
          <Link
            to="/marketplace/$id"
            params={{ id: pick.id }}
            className="underline-offset-4 hover:underline focus-visible:underline"
          >
            {pick.title}
          </Link>
        </h3>
        <p className="line-clamp-3 text-sm text-muted-foreground">{pick.summary}</p>
      </div>
      <PickFacts pick={pick} />
      <div className="mt-auto flex flex-wrap items-end justify-between gap-3 border-t pt-4">
        <div>
          <PriceTag price={pick.price} listPrice={pick.list_price} />
          <p className="text-xs text-muted-foreground">
            {pick.purchased ? 'Yours' : `On sale until ${formatDate(pick.expires_on)}`}
          </p>
        </div>
        <CartButton pick={pick} />
      </div>
    </li>
  )
}

export function PickFacts({
  pick,
}: {
  pick: { suggested_amount: string; tenure: string; expected_return: string }
}) {
  return (
    <dl className="grid grid-cols-3 gap-3 text-sm">
      <div>
        <dt className="text-muted-foreground">Invest</dt>
        <dd className="num font-medium">{formatINR(pick.suggested_amount)}</dd>
      </div>
      <div>
        <dt className="text-muted-foreground">Hold for</dt>
        <dd className="font-medium">{pick.tenure}</dd>
      </div>
      <div>
        <dt className="text-muted-foreground">Aiming for</dt>
        <dd className="font-medium">{pick.expected_return}</dd>
      </div>
    </dl>
  )
}
