import { keepPreviousData, useQuery, useSuspenseQuery } from '@tanstack/react-query'
import { getRouteApi, Link } from '@tanstack/react-router'
import { Search, ShoppingCart } from 'lucide-react'
import { useState } from 'react'

import { NativeSelect } from '@/components/shared/NativeSelect'
import { Pager } from '@/components/shared/Pager'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Skeleton } from '@/components/ui/skeleton'
import { useDebounced } from '@/hooks/useDebounced'
import { cn } from '@/lib/utils'

import { PickCard } from '../components/PickCard'
import { cartQuery, picksQuery, shelvesQuery } from '../hooks/useMarketplace'
import { CATEGORY_LABEL, options, SORT_LABEL } from '../labels'
import { PAGE_SIZE } from '../services/marketplace.api'
import type { Category, Sort } from '../types'

const route = getRouteApi('/_app/marketplace')

export function MarketplacePage() {
  const search = route.useSearch()
  const navigate = route.useNavigate()
  const shelves = useSuspenseQuery(shelvesQuery).data
  const [q, setQ] = useState('')
  const term = useDebounced(q.trim(), 300)
  const picks = useQuery({
    ...picksQuery({ ...search, q: term || undefined }),
    placeholderData: keepPreviousData,
  })
  const cartCount = useQuery(cartQuery()).data?.items.length ?? 0
  const filtered = !!(search.shelf || search.category || term)

  return (
    <div className="grid gap-8">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div className="grid max-w-prose gap-2">
          <h1 className="text-3xl font-semibold sm:text-4xl">Smart Picks</h1>
          <p className="text-muted-foreground">
            Investment ideas researched by your adviser. Buy a pick to see the exact instrument, the
            full research notes and the sources. They’re for information, not personal advice.
          </p>
        </div>
        <div className="flex gap-2">
          <Button asChild variant="ghost">
            <Link to="/marketplace/purchases">Your picks</Link>
          </Button>
          <Button asChild variant="outline">
            <Link to="/marketplace/cart">
              <ShoppingCart aria-hidden />
              Cart
              {cartCount ? <span className="num">({cartCount})</span> : null}
            </Link>
          </Button>
        </div>
      </header>

      <nav aria-label="Shelves" className="-mx-1 flex gap-2 overflow-x-auto px-1 pb-1">
        {[{ id: undefined, name: 'All picks' }, ...shelves].map((s) => {
          const active = search.shelf === s.id
          return (
            <Link
              key={s.id ?? 'all'}
              to="/marketplace"
              search={(prev) => ({ ...prev, shelf: s.id, page: undefined })}
              aria-current={active ? 'page' : undefined}
              className={cn(
                'shrink-0 rounded-full border px-3.5 py-1.5 text-sm font-medium whitespace-nowrap transition-colors hover:border-primary/60',
                active && 'border-primary bg-primary text-primary-foreground hover:border-primary',
              )}
            >
              {s.name}
            </Link>
          )
        })}
      </nav>

      <div className="grid gap-4 sm:grid-cols-[1fr_12rem_12rem] sm:items-end">
        <div className="relative">
          <Search className="absolute top-2.5 left-3 size-4 text-muted-foreground" aria-hidden />
          <Input
            type="search"
            aria-label="Search picks"
            placeholder="Search picks"
            className="pl-9"
            maxLength={100}
            value={q}
            onChange={(e) => {
              setQ(e.target.value)
              if (search.page) void navigate({ search: (s) => ({ ...s, page: undefined }) })
            }}
          />
        </div>
        <NativeSelect
          label="Asset class"
          emptyLabel="Any"
          options={options(CATEGORY_LABEL)}
          value={search.category ?? ''}
          onChange={(e) =>
            void navigate({
              search: (s) => ({
                ...s,
                category: (e.target.value || undefined) as Category | undefined,
                page: undefined,
              }),
            })
          }
        />
        <NativeSelect
          label="Sort"
          emptyLabel={null}
          options={options(SORT_LABEL)}
          value={search.sort ?? 'newest'}
          onChange={(e) =>
            void navigate({
              search: (s) => ({ ...s, sort: e.target.value as Sort, page: undefined }),
            })
          }
        />
      </div>

      {!picks.data ? (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3" aria-busy="true">
          {Array.from({ length: 3 }, (_, i) => (
            <Skeleton key={i} className="h-72" />
          ))}
        </div>
      ) : picks.data.items.length === 0 ? (
        <p className="max-w-prose rounded-lg border border-dashed p-6 text-muted-foreground">
          {filtered
            ? 'No picks match these filters. Clear the search or choose another shelf.'
            : 'No picks are on sale right now. New ones appear here as soon as your adviser publishes them.'}
        </p>
      ) : (
        <ul
          className={cn(
            'grid gap-4 sm:grid-cols-2 xl:grid-cols-3',
            picks.isPlaceholderData && 'opacity-60',
          )}
        >
          {picks.data.items.map((p) => (
            <PickCard key={p.id} pick={p} />
          ))}
        </ul>
      )}

      <Pager
        page={search.page ?? 0}
        total={picks.data?.total ?? 0}
        size={PAGE_SIZE}
        onPage={(page) => void navigate({ search: (s) => ({ ...s, page: page || undefined }) })}
      />
    </div>
  )
}
