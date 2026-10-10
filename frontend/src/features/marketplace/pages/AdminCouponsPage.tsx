import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { Plus, Search } from 'lucide-react'
import { useState } from 'react'

import { Pager } from '@/components/shared/Pager'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { TenantPicker } from '@/features/admin-tenants/components/TenantPicker'
import { EntitySheet } from '@/features/wealth/components/EntitySheet'
import { RowActions } from '@/features/wealth/components/RowActions'
import { formatDate } from '@/features/wealth/format'
import { isoDay } from '@/features/wealth/forms'
import { useDebounced } from '@/hooks/useDebounced'
import { formatMoney } from '@/lib/format'
import { cn } from '@/lib/utils'

import { CouponForm } from '../components/CouponForm'
import { adminCouponsQuery, useDeleteCoupon } from '../hooks/useCatalogueAdmin'
import { ADMIN_PAGE_SIZE } from '../services/marketplace.api'
import type { Coupon } from '../types'

export function AdminCouponsPage() {
  const [tenant, setTenant] = useState<string>()
  const [q, setQ] = useState('')
  const [page, setPage] = useState(0)
  const term = useDebounced(q.trim(), 300)
  const { data, isError, isPlaceholderData } = useQuery({
    ...adminCouponsQuery({ tenant, q: term, page }),
    placeholderData: keepPreviousData,
  })
  const [editing, setEditing] = useState<Coupon | 'new' | null>(null)
  const close = () => setEditing(null)

  return (
    <div className="grid gap-6">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-3xl font-semibold">Coupons</h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Percentage discounts shoppers enter at checkout. Each shopper can use a coupon once.
          </p>
        </div>
        <div className="flex flex-wrap items-end gap-3">
          <TenantPicker
            value={tenant}
            emptyLabel="Your tenant"
            onChange={(t) => {
              setTenant(t)
              setPage(0)
            }}
          />
          <Button onClick={() => setEditing('new')}>
            <Plus aria-hidden />
            Add a coupon
          </Button>
        </div>
      </header>

      <div className="relative sm:w-72">
        <Search className="absolute top-2.5 left-3 size-4 text-muted-foreground" aria-hidden />
        <Input
          type="search"
          aria-label="Search coupons by code"
          placeholder="Search codes"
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
                Code
              </th>
              <th scope="col" className="px-4 py-3 font-medium">
                Discount
              </th>
              <th scope="col" className="px-4 py-3 text-right font-medium">
                Used
              </th>
              <th scope="col" className="px-4 py-3 font-medium">
                Valid until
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
            {isError ? (
              <tr>
                <td colSpan={6} className="px-4 py-8 text-center text-destructive">
                  Couldn’t load coupons. Refresh the page to try again.
                </td>
              </tr>
            ) : !data ? null : data.items.length === 0 ? (
              <tr>
                <td colSpan={6} className="px-4 py-8 text-center text-muted-foreground">
                  {term ? `No coupons match “${term}”.` : 'No coupons yet.'}
                </td>
              </tr>
            ) : (
              data.items.map((c) => (
                <CouponRow key={c.id} coupon={c} onEdit={() => setEditing(c)} />
              ))
            )}
          </tbody>
        </table>
      </div>
      <Pager page={page} total={data?.total ?? 0} size={ADMIN_PAGE_SIZE} onPage={setPage} />

      <EntitySheet
        open={editing !== null}
        onClose={close}
        title={editing && editing !== 'new' ? `Edit ${editing.code}` : 'Add a coupon'}
      >
        {editing ? (
          <CouponForm
            key={editing === 'new' ? 'new' : editing.id}
            coupon={editing === 'new' ? undefined : editing}
            tenant={tenant}
            onDone={close}
          />
        ) : null}
      </EntitySheet>
    </div>
  )
}

function couponStatus(c: Coupon, today = isoDay(new Date())) {
  if (!c.is_active) return 'Switched off'
  if (today > c.expires_on) return 'Expired'
  if (c.max_uses !== null && c.uses >= c.max_uses) return 'Used up'
  return 'Usable'
}

function CouponRow({ coupon: c, onEdit }: { coupon: Coupon; onEdit: () => void }) {
  const del = useDeleteCoupon()
  const status = couponStatus(c)
  return (
    <tr>
      <td className="px-4 py-3">
        <p className="font-mono font-medium">{c.code}</p>
        {c.description ? <p className="text-muted-foreground">{c.description}</p> : null}
        {c.allowed_emails?.length ? (
          <p className="text-muted-foreground">
            Only for {c.allowed_emails.length} email
            {c.allowed_emails.length === 1 ? '' : 's'}
          </p>
        ) : null}
      </td>
      <td className="num px-4 py-3 whitespace-nowrap">
        {c.percent_off}% off
        {c.max_discount ? (
          <span className="block text-muted-foreground">up to {formatMoney(c.max_discount)}</span>
        ) : null}
      </td>
      <td className="num px-4 py-3 text-right whitespace-nowrap">
        {c.uses}
        {c.max_uses !== null ? ` of ${c.max_uses}` : null}
      </td>
      <td className="px-4 py-3 whitespace-nowrap">{formatDate(c.expires_on)}</td>
      <td className="px-4 py-3">
        <Badge
          variant={status === 'Usable' ? 'secondary' : 'outline'}
          className={status === 'Usable' ? undefined : 'text-muted-foreground'}
        >
          {status}
        </Badge>
      </td>
      <td className="px-4 py-3">
        <RowActions
          name={c.code}
          onEdit={onEdit}
          deleting={del.isPending}
          onDelete={() => del.mutate({ id: c.id, name: c.code })}
        />
      </td>
    </tr>
  )
}
