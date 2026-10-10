import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { Plus, Search } from 'lucide-react'
import { useState } from 'react'

import { NativeSelect } from '@/components/shared/NativeSelect'
import { Pager } from '@/components/shared/Pager'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { TenantPicker } from '@/features/admin-tenants/components/TenantPicker'
import { EntitySheet } from '@/features/wealth/components/EntitySheet'
import { RowActions } from '@/features/wealth/components/RowActions'
import { formatDate } from '@/features/wealth/format'
import { useDebounced } from '@/hooks/useDebounced'
import { formatMoney } from '@/lib/format'
import { cn } from '@/lib/utils'

import { PickForm } from '../components/PickForm'
import { ShelfForm } from '../components/ShelfForm'
import {
  adminPicksQuery,
  adminShelvesQuery,
  useDeletePick,
  useDeleteShelf,
} from '../hooks/useCatalogueAdmin'
import { CATEGORY_LABEL, KIND_LABEL } from '../labels'
import { ADMIN_PAGE_SIZE } from '../services/marketplace.api'
import { STATUS_LABEL, pickStatus } from '../status'
import type { AdminPick, Shelf } from '../types'

type Editing = { what: 'shelf'; shelf?: Shelf } | { what: 'pick'; pick?: AdminPick } | null

export function AdminCataloguePage() {
  const [tenant, setTenant] = useState<string>()
  const [shelf, setShelf] = useState<string>()
  const [q, setQ] = useState('')
  const [page, setPage] = useState(0)
  const term = useDebounced(q.trim(), 300)
  const shelves = useQuery(adminShelvesQuery(tenant))
  const picks = useQuery({
    ...adminPicksQuery({ tenant, shelf, q: term, page }),
    placeholderData: keepPreviousData,
  })
  const [editing, setEditing] = useState<Editing>(null)
  const close = () => setEditing(null)
  const shelfList = shelves.data ?? []
  const shelfName = new Map(shelfList.map((s) => [s.id, s.name]))

  return (
    <div className="grid gap-8">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-3xl font-semibold">Smart Picks catalogue</h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Shelves group the research picks that clients can buy with their wallet.
          </p>
        </div>
        <TenantPicker
          value={tenant}
          emptyLabel="Your tenant"
          onChange={(t) => {
            setTenant(t)
            setShelf(undefined)
            setPage(0)
          }}
        />
      </header>

      <section aria-labelledby="shelves" className="grid gap-3">
        <div className="flex items-center justify-between gap-4">
          <h2 id="shelves" className="text-xl font-semibold">
            Shelves
          </h2>
          <Button variant="outline" onClick={() => setEditing({ what: 'shelf' })}>
            <Plus aria-hidden />
            Add a shelf
          </Button>
        </div>
        {shelves.isError ? (
          <p className="text-destructive">Couldn’t load shelves. Refresh the page to try again.</p>
        ) : shelves.data && shelfList.length === 0 ? (
          <p className="rounded-lg border border-dashed p-6 text-center text-muted-foreground">
            No shelves yet. Add one, then fill it with picks.
          </p>
        ) : (
          <ul className="divide-y rounded-lg border bg-card">
            {shelfList.map((s) => (
              <ShelfRow
                key={s.id}
                shelf={s}
                onEdit={() => setEditing({ what: 'shelf', shelf: s })}
              />
            ))}
          </ul>
        )}
      </section>

      <section aria-labelledby="picks" className="grid gap-3">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <h2 id="picks" className="text-xl font-semibold">
            Picks
          </h2>
          <Button
            disabled={shelfList.length === 0}
            title={shelfList.length === 0 ? 'Add a shelf first' : undefined}
            onClick={() => setEditing({ what: 'pick' })}
          >
            <Plus aria-hidden />
            Add a pick
          </Button>
        </div>
        <div className="flex flex-wrap items-end gap-3">
          <div className="relative w-full sm:w-72">
            <Search className="absolute top-2.5 left-3 size-4 text-muted-foreground" aria-hidden />
            <Input
              type="search"
              aria-label="Search picks by title"
              placeholder="Search picks"
              className="pl-9"
              value={q}
              onChange={(e) => {
                setQ(e.target.value)
                setPage(0)
              }}
            />
          </div>
          <div className="w-full sm:w-56">
            <NativeSelect
              label="Shelf"
              emptyLabel="All shelves"
              options={shelfList.map((s) => ({ value: s.id, label: s.name }))}
              value={shelf ?? ''}
              onChange={(e) => {
                setShelf(e.target.value || undefined)
                setPage(0)
              }}
            />
          </div>
        </div>

        <div
          className={cn(
            'overflow-x-auto rounded-lg border bg-card',
            picks.isPlaceholderData && 'opacity-60',
          )}
        >
          <table className="w-full text-sm">
            <thead className="border-b text-left text-muted-foreground">
              <tr>
                <th scope="col" className="px-4 py-3 font-medium">
                  Pick
                </th>
                <th scope="col" className="px-4 py-3 text-right font-medium">
                  Price
                </th>
                <th scope="col" className="px-4 py-3 font-medium">
                  On sale
                </th>
                <th scope="col" className="px-4 py-3 font-medium">
                  Status
                </th>
                <th scope="col" className="px-4 py-3">
                  <span className="sr-only">Actions</span>
                </th>
              </tr>
            </thead>
            <tbody className="divide-y">
              {picks.isError ? (
                <tr>
                  <td colSpan={5} className="px-4 py-8 text-center text-destructive">
                    Couldn’t load picks. Refresh the page to try again.
                  </td>
                </tr>
              ) : !picks.data ? null : picks.data.items.length === 0 ? (
                <tr>
                  <td colSpan={5} className="px-4 py-8 text-center text-muted-foreground">
                    {term || shelf ? 'No picks match these filters.' : 'No picks yet.'}
                  </td>
                </tr>
              ) : (
                picks.data.items.map((p) => (
                  <PickRow
                    key={p.id}
                    pick={p}
                    shelf={shelfName.get(p.type_id)}
                    onEdit={() => setEditing({ what: 'pick', pick: p })}
                  />
                ))
              )}
            </tbody>
          </table>
        </div>
        <Pager page={page} total={picks.data?.total ?? 0} size={ADMIN_PAGE_SIZE} onPage={setPage} />
      </section>

      <EntitySheet
        open={editing !== null}
        onClose={close}
        title={
          editing?.what === 'shelf'
            ? editing.shelf
              ? `Edit ${editing.shelf.name}`
              : 'Add a shelf'
            : editing?.pick
              ? 'Edit pick'
              : 'Add a pick'
        }
      >
        {editing?.what === 'shelf' ? (
          <ShelfForm
            key={editing.shelf?.id ?? 'new'}
            shelf={editing.shelf}
            tenant={tenant}
            onDone={close}
          />
        ) : editing?.what === 'pick' ? (
          <PickForm
            key={editing.pick?.id ?? 'new'}
            pick={editing.pick}
            shelves={shelfList}
            tenant={tenant}
            onDone={close}
          />
        ) : null}
      </EntitySheet>
    </div>
  )
}

function ShelfRow({ shelf: s, onEdit }: { shelf: Shelf; onEdit: () => void }) {
  const del = useDeleteShelf()
  return (
    <li className="flex items-center gap-4 px-4 py-3">
      <div className="min-w-0 flex-1">
        <p className="font-medium">
          {s.name}
          {s.is_active ? null : (
            <Badge variant="outline" className="ml-2 align-middle text-muted-foreground">
              Hidden
            </Badge>
          )}
        </p>
        <p className="text-sm text-muted-foreground">
          {KIND_LABEL[s.kind]}
          {s.description ? `. ${s.description}` : null}
        </p>
      </div>
      <RowActions
        name={s.name}
        onEdit={onEdit}
        deleting={del.isPending}
        onDelete={() => del.mutate({ id: s.id, name: s.name })}
      />
    </li>
  )
}

function PickRow({
  pick: p,
  shelf,
  onEdit,
}: {
  pick: AdminPick
  shelf: string | undefined
  onEdit: () => void
}) {
  const del = useDeletePick()
  const status = pickStatus(p)
  return (
    <tr>
      <td className="px-4 py-3">
        <p className="font-medium">{p.title}</p>
        <p className="text-muted-foreground">
          {shelf ?? 'Unknown shelf'}, {CATEGORY_LABEL[p.category]}
        </p>
      </td>
      <td className="num px-4 py-3 text-right whitespace-nowrap">
        {Number(p.price) === 0 ? 'Free' : formatMoney(p.price)}
        {Number(p.list_price) > Number(p.price) ? (
          <s className="block text-muted-foreground">
            <span className="sr-only">was </span>
            {formatMoney(p.list_price)}
          </s>
        ) : null}
      </td>
      <td className="px-4 py-3 whitespace-nowrap">
        {formatDate(p.published_on)} to {formatDate(p.expires_on)}
      </td>
      <td className="px-4 py-3">
        <Badge
          variant={status === 'live' ? 'secondary' : 'outline'}
          className={status === 'live' ? undefined : 'text-muted-foreground'}
        >
          {STATUS_LABEL[status]}
        </Badge>
      </td>
      <td className="px-4 py-3">
        <RowActions
          name={p.title}
          onEdit={onEdit}
          deleting={del.isPending}
          onDelete={() => del.mutate({ id: p.id, name: p.title })}
        />
      </td>
    </tr>
  )
}
