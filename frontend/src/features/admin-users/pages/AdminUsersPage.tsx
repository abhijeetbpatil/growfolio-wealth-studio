import { useQuery } from '@tanstack/react-query'
import { Link } from '@tanstack/react-router'
import { Search } from 'lucide-react'
import { useDeferredValue, useState } from 'react'

import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Skeleton } from '@/components/ui/skeleton'
import { can, useMe } from '@/features/auth/hooks/useSession'

import {
  PAGE_SIZE,
  rolesQuery,
  useAdminUsers,
  useSetActive,
  useSetRole,
} from '../hooks/useAdminUsers'
import type { AdminUser } from '../types'

export function AdminUsersPage() {
  const [q, setQ] = useState('')
  const [page, setPage] = useState(0)
  const deferredQ = useDeferredValue(q.trim())
  const { data, isPending, isError } = useAdminUsers(deferredQ, page)
  const pages = data ? Math.max(1, Math.ceil(data.total / PAGE_SIZE)) : 1

  return (
    <div className="grid gap-6">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-3xl font-semibold">Users</h1>
          <p className="mt-1 text-sm text-muted-foreground">
            {data ? `${data.total.toLocaleString('en-IN')} accounts. ` : ''}
            What each role can do is set under{' '}
            <Link to="/admin/roles" className="underline underline-offset-4">
              Roles
            </Link>
            .
          </p>
        </div>
        <div className="relative w-full sm:w-72">
          <Search className="absolute top-2.5 left-3 size-4 text-muted-foreground" aria-hidden />
          <Input
            type="search"
            aria-label="Search by name or email"
            placeholder="Search by name or email"
            className="pl-9"
            value={q}
            onChange={(e) => {
              setQ(e.target.value)
              setPage(0)
            }}
          />
        </div>
      </header>

      <div className="overflow-x-auto rounded-lg border bg-card">
        <table className="w-full text-sm">
          <thead className="border-b text-left text-muted-foreground">
            <tr>
              <th scope="col" className="px-4 py-3 font-medium">
                Name
              </th>
              <th scope="col" className="px-4 py-3 font-medium">
                Role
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
            {isPending ? (
              <SkeletonRows />
            ) : isError ? (
              <tr>
                <td colSpan={4} className="px-4 py-8 text-center text-destructive">
                  Couldn’t load users. Refresh the page to try again.
                </td>
              </tr>
            ) : data.items.length === 0 ? (
              <tr>
                <td colSpan={4} className="px-4 py-8 text-center text-muted-foreground">
                  No accounts match “{deferredQ}”.
                </td>
              </tr>
            ) : (
              data.items.map((u) => <UserRow key={u.id} user={u} />)
            )}
          </tbody>
        </table>
      </div>

      {pages > 1 ? (
        <nav aria-label="Pagination" className="flex items-center justify-end gap-3 text-sm">
          <span className="num text-muted-foreground">
            Page {page + 1} of {pages}
          </span>
          <Button
            variant="outline"
            size="sm"
            disabled={page === 0}
            onClick={() => setPage(page - 1)}
          >
            Previous
          </Button>
          <Button
            variant="outline"
            size="sm"
            disabled={page + 1 >= pages}
            onClick={() => setPage(page + 1)}
          >
            Next
          </Button>
        </nav>
      ) : null}
    </div>
  )
}

function UserRow({ user }: { user: AdminUser }) {
  const me = useMe()
  const setRole = useSetRole()
  const setActive = useSetActive()
  const { data: allRoles = [] } = useQuery(rolesQuery)
  const self = user.id === me.id
  const isSuper = me.role === 'super_admin'
  // Mirrors the API rules; the server enforces them regardless.
  const editable =
    can(me, 'users.manage_roles') && !self && (isSuper || user.role !== 'super_admin')
  const roles = allRoles.filter((r) => isSuper || r.key !== 'super_admin')
  const label = (key: string) => allRoles.find((r) => r.key === key)?.name ?? key
  const name = `${user.first_name} ${user.last_name}`

  return (
    <tr>
      <td className="px-4 py-3">
        <p className="font-medium">
          {name}
          {self ? <span className="font-normal text-muted-foreground"> (you)</span> : null}
        </p>
        <p className="text-muted-foreground">{user.email}</p>
      </td>
      <td className="px-4 py-3">
        {editable ? (
          <select
            aria-label={`Role for ${name}`}
            value={user.role}
            disabled={setRole.isPending}
            onChange={(e) =>
              setRole.mutate({ id: user.id, role: e.target.value, label: label(e.target.value) })
            }
            className="h-8 rounded-md border border-input bg-card px-2 outline-none focus-visible:ring-[3px] focus-visible:ring-ring/50"
          >
            {roles.map((r) => (
              <option key={r.key} value={r.key}>
                {r.name}
              </option>
            ))}
          </select>
        ) : (
          label(user.role)
        )}
      </td>
      <td className="px-4 py-3">
        {user.is_active ? (
          <Badge variant="secondary">Active</Badge>
        ) : (
          <Badge variant="outline" className="text-muted-foreground">
            Deactivated
          </Badge>
        )}
      </td>
      <td className="px-4 py-3 text-right">
        {editable ? (
          <Button
            variant="ghost"
            size="sm"
            disabled={setActive.isPending}
            onClick={() => setActive.mutate({ id: user.id, active: !user.is_active })}
          >
            {user.is_active ? 'Deactivate' : 'Reactivate'}
          </Button>
        ) : null}
      </td>
    </tr>
  )
}

function SkeletonRows() {
  return Array.from({ length: 5 }, (_, i) => (
    <tr key={i}>
      <td className="px-4 py-3" colSpan={4}>
        <Skeleton className="h-9 w-full" />
      </td>
    </tr>
  ))
}
