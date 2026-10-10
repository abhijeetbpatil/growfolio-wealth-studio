import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { Link, useNavigate } from '@tanstack/react-router'
import { ArrowLeft, TicketPercent, X } from 'lucide-react'
import { useState, type FormEvent, type ReactNode } from 'react'
import { toast } from 'sonner'

import { FormError } from '@/components/shared/FormError'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { ApiError } from '@/lib/api/client'
import { formatMoney } from '@/lib/format'

import { cartQuery, useCartToggle, useCheckout } from '../hooks/useMarketplace'
import type { Cart } from '../types'

const MAX_CODE = 30

export function CartPage() {
  const [applied, setApplied] = useState('')
  const { data: cart } = useQuery({ ...cartQuery(applied), placeholderData: keepPreviousData })
  if (!cart) return null // the route loader fills the cache before this renders

  return (
    <div className="grid gap-8">
      <Link
        to="/marketplace"
        className="inline-flex w-fit items-center gap-1.5 text-sm text-muted-foreground hover:text-foreground"
      >
        <ArrowLeft className="size-4" aria-hidden />
        Smart Picks
      </Link>
      <h1 className="text-3xl font-semibold sm:text-4xl">Your cart</h1>

      {cart.items.length === 0 ? (
        <p className="max-w-prose rounded-lg border border-dashed p-6 text-muted-foreground">
          Your cart is empty.{' '}
          <Link to="/marketplace" className="text-primary underline underline-offset-4">
            Browse Smart Picks
          </Link>{' '}
          to find ideas worth a closer look.
        </p>
      ) : (
        <div className="grid gap-8 lg:grid-cols-[1fr_22rem] lg:items-start">
          <Lines cart={cart} />
          <div className="grid gap-4">
            <CouponBox cart={cart} applied={applied} onApply={setApplied} />
            <Summary cart={cart} onCouponGone={() => setApplied('')} />
          </div>
        </div>
      )}
    </div>
  )
}

function Lines({ cart }: { cart: Cart }) {
  const toggle = useCartToggle()
  return (
    <ul className="divide-y rounded-lg border bg-card">
      {cart.items.map((line) => {
        const reduced = Number(line.paid) < Number(line.list_price)
        return (
          <li key={line.recommendation_id} className="flex items-start gap-3 py-4 pr-2 pl-5">
            <div className="grid min-w-0 flex-1 gap-0.5">
              <Link
                to="/marketplace/$id"
                params={{ id: line.recommendation_id }}
                className="font-medium underline-offset-4 hover:underline"
              >
                {line.title}
              </Link>
              <span className="text-sm text-muted-foreground">{line.type_name}</span>
            </div>
            <div className="text-right">
              <p className="num font-medium">{formatMoney(line.paid)}</p>
              {reduced ? (
                <s className="num text-sm text-muted-foreground">
                  <span className="sr-only">was </span>
                  {formatMoney(line.list_price)}
                </s>
              ) : null}
            </div>
            <Button
              variant="ghost"
              size="icon"
              aria-label={`Remove ${line.title}`}
              disabled={toggle.isPending}
              onClick={() =>
                toggle.mutate({ id: line.recommendation_id, add: false, title: line.title })
              }
            >
              <X aria-hidden />
            </Button>
          </li>
        )
      })}
    </ul>
  )
}

function CouponBox({
  cart,
  applied,
  onApply,
}: {
  cart: Cart
  applied: string
  onApply: (code: string) => void
}) {
  const [code, setCode] = useState('')
  if (cart.coupon)
    return (
      <div className="flex items-center gap-3 rounded-lg border border-gain/40 bg-card px-4 py-3">
        <TicketPercent className="size-5 shrink-0 text-gain" aria-hidden />
        <p className="flex-1 text-sm">
          <span className="font-semibold">{cart.coupon.code}</span> applied,{' '}
          {cart.coupon.percent_off}% off
        </p>
        <Button variant="ghost" size="sm" onClick={() => onApply('')}>
          Remove
        </Button>
      </div>
    )

  const submit = (e: FormEvent) => {
    e.preventDefault()
    if (code.trim()) onApply(code.trim().toUpperCase())
  }
  const error = applied ? cart.coupon_error : null
  return (
    <form onSubmit={submit} className="grid gap-1.5 rounded-lg border bg-card p-4" noValidate>
      <Label htmlFor="coupon">Coupon code</Label>
      <div className="flex gap-2">
        <Input
          id="coupon"
          autoComplete="off"
          autoCapitalize="characters"
          spellCheck={false}
          maxLength={MAX_CODE}
          value={code}
          onChange={(e) => setCode(e.target.value)}
          aria-invalid={!!error}
          aria-describedby={error ? 'coupon-error' : undefined}
          className="uppercase"
        />
        <Button type="submit" variant="outline" disabled={!code.trim()}>
          Apply
        </Button>
      </div>
      {error ? (
        <p id="coupon-error" className="text-sm text-destructive">
          {error}
        </p>
      ) : null}
    </form>
  )
}

function Summary({ cart, onCouponGone }: { cart: Cart; onCouponGone: () => void }) {
  const navigate = useNavigate()
  const checkout = useCheckout()
  // One key per confirmed attempt: a double submit or a retried request can't buy twice.
  const [key, setKey] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const free = Number(cart.total) === 0
  const short = Number(cart.shortfall) > 0

  const pay = async () => {
    if (!key) return
    setError(null)
    try {
      const order = await checkout.mutateAsync({
        coupon: cart.coupon?.code ?? null,
        total: cart.total,
        key,
      })
      toast.success(`Order ${order.reference} placed. Your research is ready.`)
      await navigate({ to: '/marketplace/purchases' })
    } catch (err) {
      setKey(null)
      if (!(err instanceof ApiError)) {
        setError('Could not reach Growfolio. Check your connection, then try again.')
        return
      }
      if (err.code === 'price_changed')
        setError(
          'The total changed since you opened your cart. Check the new total, then buy again.',
        )
      else if (err.code === 'coupon_invalid') {
        onCouponGone()
        setError(`${err.message}. We’ve taken it off; check the total, then buy again.`)
      } else setError(err.message)
    }
  }

  return (
    <section aria-labelledby="summary" className="grid gap-4 rounded-lg border bg-card p-5">
      <h2 id="summary" className="font-semibold">
        Order summary
      </h2>
      <dl className="grid gap-2 text-sm">
        <Row label="Price">{formatMoney(cart.list_total)}</Row>
        {Number(cart.savings) > 0 ? (
          <Row label="Offer savings" className="text-gain">
            −{formatMoney(cart.savings)}
          </Row>
        ) : null}
        {cart.coupon ? (
          <Row label={`Coupon ${cart.coupon.code}`} className="text-gain">
            −{formatMoney(cart.coupon.discount)}
          </Row>
        ) : null}
        <Row label="Total" className="border-t pt-2 text-base font-semibold">
          {formatMoney(cart.total)}
        </Row>
      </dl>

      {free ? null : (
        <p className="text-sm text-muted-foreground">
          Paid from your{' '}
          <Link to="/wallet" className="text-primary underline underline-offset-4">
            wallet
          </Link>
          , which has{' '}
          <span className="num text-foreground">{formatMoney(cart.wallet_balance)}</span>.
        </p>
      )}
      {short ? (
        <p role="status" className="rounded-md bg-loss/10 px-3 py-2 text-sm text-loss">
          Your wallet is <span className="num font-semibold">{formatMoney(cart.shortfall)}</span>{' '}
          short. Ask your adviser to add money, or remove a pick.
        </p>
      ) : null}
      <FormError message={error} />

      {key ? (
        <div className="grid gap-3 rounded-md border border-primary/40 p-3">
          <p className="text-sm">
            {free
              ? 'Nothing will be taken from your wallet.'
              : `${formatMoney(cart.total)} will be taken from your wallet. Purchases can’t be refunded.`}
          </p>
          <div className="flex gap-2">
            <Button onClick={() => void pay()} disabled={checkout.isPending}>
              {checkout.isPending ? 'Buying…' : 'Confirm purchase'}
            </Button>
            <Button variant="ghost" disabled={checkout.isPending} onClick={() => setKey(null)}>
              Back
            </Button>
          </div>
        </div>
      ) : (
        <Button
          size="lg"
          disabled={short}
          onClick={() => {
            setError(null)
            setKey(crypto.randomUUID())
          }}
        >
          {free ? 'Get these picks free' : `Buy for ${formatMoney(cart.total)}`}
        </Button>
      )}
    </section>
  )
}

function Row({
  label,
  className,
  children,
}: {
  label: string
  className?: string
  children: ReactNode
}) {
  return (
    <div className={`flex justify-between gap-4 ${className ?? ''}`}>
      <dt>{label}</dt>
      <dd className="num">{children}</dd>
    </div>
  )
}
