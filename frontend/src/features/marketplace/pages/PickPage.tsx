import { useSuspenseQuery } from '@tanstack/react-query'
import { getRouteApi, Link } from '@tanstack/react-router'
import { ArrowLeft, ExternalLink, LockKeyhole } from 'lucide-react'

import { usePageSubject } from '@/features/ai/hooks/usePageSubject'
import { formatDate } from '@/features/wealth/format'

import { CartButton } from '../components/CartButton'
import { PickFacts } from '../components/PickCard'
import { PriceTag } from '../components/PriceTag'
import { pickQuery } from '../hooks/useMarketplace'
import { CATEGORY_LABEL, KIND_LABEL } from '../labels'
import type { PickDetail } from '../types'

const route = getRouteApi('/_app/marketplace/$id')

export function PickPage() {
  const { id } = route.useParams()
  const pick = useSuspenseQuery(pickQuery(id)).data
  // Only buyers can ask about a pick: the answers come from its paid research notes.
  usePageSubject(pick.premium ? { kind: 'pick', id: pick.id } : null, 'this pick')

  return (
    <article className="grid gap-8">
      <Link
        to="/marketplace"
        className="inline-flex w-fit items-center gap-1.5 text-sm text-muted-foreground hover:text-foreground"
      >
        <ArrowLeft className="size-4" aria-hidden />
        All picks
      </Link>

      <div className="grid gap-8 lg:grid-cols-[1fr_20rem] lg:items-start">
        <div className="grid gap-8">
          <header className="grid max-w-prose gap-3">
            <p className="text-sm text-muted-foreground">
              {pick.type_name} ({KIND_LABEL[pick.kind]}), {CATEGORY_LABEL[pick.category]}
            </p>
            <h1 className="text-3xl font-semibold sm:text-4xl">{pick.title}</h1>
            <p className="whitespace-pre-line">{pick.summary}</p>
          </header>
          <div className="max-w-prose rounded-lg border bg-card p-5">
            <PickFacts pick={pick} />
          </div>
          {pick.premium ? <Research premium={pick.premium} /> : <Locked />}
        </div>

        <aside className="grid gap-4 rounded-lg border bg-card p-5 lg:sticky lg:top-6">
          {pick.purchased ? (
            <>
              <p className="font-semibold">You own this pick</p>
              <p className="text-sm text-muted-foreground">
                The research stays available to you
                {pick.expired ? ', even though it’s no longer on sale.' : '.'}
              </p>
              <Link
                to="/marketplace/purchases"
                className="text-sm text-primary underline underline-offset-4"
              >
                See your orders
              </Link>
            </>
          ) : (
            <>
              <PriceTag price={pick.price} listPrice={pick.list_price} />
              <p className="text-sm text-muted-foreground">
                Published {formatDate(pick.published_on)}. On sale until{' '}
                {formatDate(pick.expires_on)}.
              </p>
              <CartButton pick={pick} size="default" />
              {pick.in_cart ? (
                <Link
                  to="/marketplace/cart"
                  className="text-sm text-primary underline underline-offset-4"
                >
                  Go to your cart
                </Link>
              ) : null}
            </>
          )}
        </aside>
      </div>
    </article>
  )
}

function Research({ premium }: { premium: NonNullable<PickDetail['premium']> }) {
  return (
    <section aria-labelledby="research" className="grid max-w-prose gap-5">
      <h2 id="research" className="text-xl font-semibold">
        Research
      </h2>
      <div className="rounded-lg border-l-4 border-primary bg-card px-5 py-4">
        <p className="text-sm text-muted-foreground">Instrument</p>
        <p className="font-display text-lg font-semibold">{premium.instrument}</p>
      </div>
      <p className="leading-relaxed whitespace-pre-line">{premium.research_notes}</p>
      {premium.links.length ? (
        <div className="grid gap-2">
          <h3 className="font-semibold">Sources</h3>
          <ul className="grid gap-1.5">
            {premium.links.map((href) => (
              <li key={href}>
                <a
                  href={href}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1.5 break-all text-primary underline underline-offset-4"
                >
                  {new URL(href).hostname}
                  <ExternalLink className="size-3.5 shrink-0" aria-hidden />
                  <span className="sr-only">(opens in a new tab)</span>
                </a>
              </li>
            ))}
          </ul>
        </div>
      ) : null}
    </section>
  )
}

function Locked() {
  return (
    <section className="flex max-w-prose gap-4 rounded-lg border border-dashed p-5">
      <LockKeyhole className="mt-0.5 size-5 shrink-0 text-muted-foreground" aria-hidden />
      <div className="grid gap-1">
        <h2 className="font-semibold">The research unlocks when you buy this pick</h2>
        <p className="text-sm text-muted-foreground">
          You’ll see the exact instrument to invest in, your adviser’s full notes and the sources
          they used. It stays yours after the pick comes off sale.
        </p>
      </div>
    </section>
  )
}
