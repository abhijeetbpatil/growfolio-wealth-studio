import { formatMoney } from '@/lib/format'
import { cn } from '@/lib/utils'

/** Offer price, with the list price struck through when it's lower. */
export function PriceTag({
  price,
  listPrice,
  className,
}: {
  price: string
  listPrice: string
  className?: string
}) {
  const reduced = Number(listPrice) > Number(price)
  return (
    <p className={cn('flex flex-wrap items-baseline gap-x-2', className)}>
      <span className="num font-display text-2xl font-semibold">
        {Number(price) === 0 ? 'Free' : formatMoney(price)}
      </span>
      {reduced ? (
        <s className="num text-sm text-muted-foreground">
          <span className="sr-only">was </span>
          {formatMoney(listPrice)}
        </s>
      ) : null}
    </p>
  )
}
