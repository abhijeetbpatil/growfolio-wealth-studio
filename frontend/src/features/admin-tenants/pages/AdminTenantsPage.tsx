import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { Plus, Search } from 'lucide-react'
import { useState } from 'react'

import { Pager } from '@/components/shared/Pager'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { useMe } from '@/features/auth/hooks/useSession'
import { EntitySheet } from '@/features/wealth/components/EntitySheet'
import { useDebounced } from '@/hooks/useDebounced'
import { cn } from '@/lib/utils'

import { TenantForm } from '../components/TenantForm'
import { tenantsQuery, useSetTenantActive } from '../hooks/useTenants'
import { PAGE_SIZE } from '../services/tenants.api'
import type { Tenant } from '../types'

export function AdminTenantsPage() {
  const [q, setQ] = useState('')
  const [page, setPage] = useState(0)
  const term = useDebounced(q.trim(), 300)
  const { data, isError, isPlaceholderData } = useQuery({
    ...tenantsQuery(term, page),
    placeholderData: keepPreviousData,
  })
  const [editing, setEditing] = useState<Tenant | 'new' | null>(null)
  const close = () => setEditing(null)

  return (
    <div className="grid gap-6">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-3xl font-semibold">Tenants</h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Each tenant is a firm with its own users, catalogue, coupons and wallets.
          </p>
        </div>
        <Button onClick={() => setEditing('new')}>
          <Plus aria-hidden />
          Add a tenant
        </Button>
      </header>

      <div className="relative sm:w-72">
        <Search className="absolute top-2.5 left-3 size-4 text-muted-foreground" aria-hidden />
        <Input
          type="search"
          aria-label="Search by name or short name"
          placeholder="Search tenants"
          className="pl-9"
          value={q}
          onChange={(e) => {
            setQ(e.target.value)
            setPage(0)
          }}
        />
      </div>

      <div
        className={cn(
          'overflow-x-auto rounded-lg border bg-card',
          isPlaceholderData && 'opacity-60',
        )}
      >
        <table className="w-full text-sm">
          <thead className="border-b text-left text-muted-foreground">
            <tr>
              <th scope="col" className="px-4 py-3 font-medium">
                Tenant
              </th>
              <th scope="col" className="px-4 py-3 font-medium">
                Owner
              </th>
              <th scope="col" className="px-4 py-3 text-right font-medium">
                Users
              </th>
              <th scope="col" className="px-4 py-3 font-medium">
                Status
              </th>
              <th scope="col" className="px-4 py-3 font-medium">
                <span className="sr-only">Actions</span>
              </th>
            </tr>
          </thead>
          <tbody className="divide-y">
            {isError ? (
              <tr>
                <td colSpan={5} className="px-4 py-8 text-center text-destructive">
                  Couldn’t load tenants. Refresh the page to try again.
                </td>
              </tr>
            ) : !data ? null : data.items.length === 0 ? (
              <tr>
                <td colSpan={5} className="px-4 py-8 text-center text-muted-foreground">
                  No tenants match “{term}”.
                </td>
              </tr>
            ) : (
              data.items.map((t) => (
                <TenantRow key={t.id} tenant={t} onEdit={() => setEditing(t)} />
              ))
            )}
          </tbody>
        </table>
      </div>
      <Pager page={page} total={data?.total ?? 0} size={PAGE_SIZE} onPage={setPage} />

      <EntitySheet
        open={editing !== null}
        onClose={close}
        title={editing && editing !== 'new' ? `Edit ${editing.name}` : 'Add a tenant'}
      >
        {editing ? (
          <TenantForm
            key={editing === 'new' ? 'new' : editing.id}
            tenant={editing === 'new' ? undefined : editing}
            onDone={close}
          />
        ) : null}
      </EntitySheet>
    </div>
  )
}

function TenantRow({ tenant: t, onEdit }: { tenant: Tenant; onEdit: () => void }) {
  const me = useMe()
  const setActive = useSetTenantActive()
  // Mirrors the API: the default tenant and your own can't be switched off.
  const locked = t.is_default || t.id === me.tenant_id
  return (
    <tr>
      <td className="px-4 py-3">
        <p className="font-medium">
          {t.name}
          {t.is_default ? (
            <Badge variant="outline" className="ml-2 align-middle">
              Default
            </Badge>
          ) : null}
        </p>
        <p className="text-muted-foreground">
          {t.slug}, {t.city}
        </p>
      </td>
      <td className="px-4 py-3">
        <p>
          {t.owner_first_name} {t.owner_last_name}
        </p>
        <p className="text-muted-foreground">{t.owner_email}</p>
      </td>
      <td className="num px-4 py-3 text-right">{t.user_count.toLocaleString('en-IN')}</td>
      <td className="px-4 py-3">
        {t.is_active ? (
          <Badge variant="secondary">Active</Badge>
        ) : (
          <Badge variant="outline" className="text-muted-foreground">
            Deactivated
          </Badge>
        )}
      </td>
      <td className="px-4 py-3 text-right whitespace-nowrap">
        <Button variant="ghost" size="sm" onClick={onEdit}>
          Edit
        </Button>
        {locked ? null : (
          <Button
            variant="ghost"
            size="sm"
            disabled={setActive.isPending}
            onClick={() => {
              const off = t.is_active
              if (
                !off ||
                window.confirm(
                  `Deactivate ${t.name}? Its ${t.user_count} users are signed out and can’t sign in until you reactivate it.`,
                )
              )
                setActive.mutate({ id: t.id, active: !off, name: t.name })
            }}
          >
            {t.is_active ? 'Deactivate' : 'Reactivate'}
          </Button>
        )}
      </td>
    </tr>
  )
}
