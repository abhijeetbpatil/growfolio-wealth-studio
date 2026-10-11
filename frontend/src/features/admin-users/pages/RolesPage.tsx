import { useQuery } from '@tanstack/react-query'
import { Lock, Plus } from 'lucide-react'
import { useState, type FormEvent } from 'react'

import { FormField } from '@/components/shared/FormField'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { can, useMe } from '@/features/auth/hooks/useSession'
import { cn } from '@/lib/utils'

import { permissionsQuery, rolesQuery, useDeleteRole, useSaveRole } from '../hooks/useAdminUsers'
import type { PermissionInfo, PermissionKey, RoleInfo } from '../types'

const NEW = '__new__'

export function RolesPage() {
  const roles = useQuery(rolesQuery)
  const perms = useQuery(permissionsQuery)
  const manage = can(useMe(), 'roles.manage')
  const [selected, setSelected] = useState<string>()

  const current = selected ?? roles.data?.[0]?.key
  const role = roles.data?.find((r) => r.key === current)

  return (
    <div className="grid gap-6">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-3xl font-semibold">Roles and permissions</h1>
          <p className="mt-1 max-w-prose text-sm text-muted-foreground">
            A role is a set of permissions. Everyone with the role gets them on their next request.
            {manage ? null : ' Only the super admin can change them.'}
          </p>
        </div>
        {manage ? (
          <Button onClick={() => setSelected(NEW)}>
            <Plus aria-hidden /> New role
          </Button>
        ) : null}
      </header>

      {roles.isError || perms.isError ? (
        <p role="alert" className="text-destructive">
          Couldn’t load roles. Refresh the page to try again.
        </p>
      ) : !roles.data || !perms.data ? (
        <Skeleton className="h-96 w-full" />
      ) : (
        <div className="grid items-start gap-6 lg:grid-cols-[16rem_1fr]">
          <nav aria-label="Roles" className="grid gap-1 rounded-lg border bg-card p-2">
            {roles.data.map((r) => (
              <button
                key={r.key}
                type="button"
                aria-current={r.key === current ? 'true' : undefined}
                onClick={() => setSelected(r.key)}
                className={cn(
                  'flex items-center justify-between gap-2 rounded-md px-3 py-2 text-left text-sm hover:bg-muted',
                  r.key === current && 'bg-muted font-medium',
                )}
              >
                <span className="truncate">{r.name}</span>
                <span className="num shrink-0 text-xs text-muted-foreground">
                  {r.user_count.toLocaleString('en-IN')} {r.user_count === 1 ? 'user' : 'users'}
                </span>
              </button>
            ))}
          </nav>
          {current === NEW ? (
            <RoleEditor
              key={NEW}
              catalog={perms.data}
              manage={manage}
              onSaved={(r) => setSelected(r.key)}
            />
          ) : role ? (
            <RoleEditor
              key={role.key}
              role={role}
              catalog={perms.data}
              manage={manage}
              onDeleted={() => setSelected(undefined)}
            />
          ) : null}
        </div>
      )}
    </div>
  )
}

function RoleEditor({
  role,
  catalog,
  manage,
  onSaved,
  onDeleted,
}: {
  role?: RoleInfo
  catalog: PermissionInfo[]
  manage: boolean
  onSaved?: (r: RoleInfo) => void
  onDeleted?: () => void
}) {
  const save = useSaveRole()
  const remove = useDeleteRole()
  const [name, setName] = useState(role?.name ?? '')
  const [description, setDescription] = useState(role?.description ?? '')
  const [held, setHeld] = useState<Set<PermissionKey>>(() => new Set(role?.permissions ?? []))
  const editable = manage && (role?.editable ?? true)
  const isSuper = role?.key === 'super_admin'

  const groups = new Map<string, PermissionInfo[]>()
  for (const p of catalog) groups.set(p.group, [...(groups.get(p.group) ?? []), p])
  const toggle = (key: PermissionKey, on: boolean) =>
    setHeld((prev) => {
      const next = new Set(prev)
      if (on) next.add(key)
      else next.delete(key)
      return next
    })

  const submit = (e: FormEvent) => {
    e.preventDefault()
    save.mutate(
      {
        key: role?.key,
        body: { name: name.trim(), description: description.trim(), permissions: [...held] },
      },
      { onSuccess: (r) => onSaved?.(r) },
    )
  }

  return (
    <form onSubmit={submit} className="grid gap-6 rounded-lg border bg-card p-4 sm:p-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="text-xl font-semibold">{role ? role.name : 'New role'}</h2>
          {role ? (
            <p className="mt-1 text-sm text-muted-foreground">
              {role.is_builtin ? 'Built-in role. ' : 'Custom role. '}
              {isSuper ? 'Always holds every permission.' : null}
            </p>
          ) : null}
        </div>
        {role?.is_builtin ? <Badge variant="secondary">Built-in</Badge> : null}
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        <FormField
          label="Name"
          value={name}
          required
          maxLength={60}
          disabled={!editable || role?.is_builtin}
          hint={role?.is_builtin ? 'Built-in roles keep their names.' : undefined}
          onChange={(e) => setName(e.target.value)}
        />
        <FormField
          label="Description"
          value={description}
          maxLength={200}
          disabled={!editable}
          onChange={(e) => setDescription(e.target.value)}
        />
      </div>

      <div className="grid gap-6 md:grid-cols-2">
        {[...groups].map(([group, items]) => (
          <fieldset key={group} className="grid content-start gap-3">
            <legend className="mb-2 font-semibold">{group}</legend>
            {items.map((p) => {
              const locked = p.platform_only && !isSuper
              return (
                <label key={p.key} className="flex items-start gap-2.5 text-sm">
                  <input
                    type="checkbox"
                    className="mt-0.5 size-4 shrink-0 accent-primary"
                    checked={isSuper || held.has(p.key)}
                    disabled={!editable || locked}
                    onChange={(e) => toggle(p.key, e.target.checked)}
                  />
                  <span>
                    <span className="flex items-center gap-1.5 font-medium">
                      {p.label}
                      {locked ? (
                        <>
                          <Lock className="size-3.5 text-muted-foreground" aria-hidden />
                          <span className="font-normal text-muted-foreground">
                            Super admin only
                          </span>
                        </>
                      ) : null}
                    </span>
                    <span className="block text-muted-foreground">{p.description}</span>
                  </span>
                </label>
              )
            })}
          </fieldset>
        ))}
      </div>

      {editable ? (
        <div className="flex flex-wrap items-center justify-between gap-3 border-t pt-4">
          <Button type="submit" disabled={save.isPending || !name.trim()}>
            {role ? 'Save role' : 'Create role'}
          </Button>
          {role && !role.is_builtin ? (
            <Button
              type="button"
              variant="ghost"
              className="text-destructive"
              disabled={remove.isPending || role.user_count > 0}
              title={role.user_count > 0 ? 'Move its users to another role first' : undefined}
              onClick={() => {
                if (window.confirm(`Delete “${role.name}”? This can’t be undone.`))
                  remove.mutate({ key: role.key, name: role.name }, { onSuccess: onDeleted })
              }}
            >
              Delete role
            </Button>
          ) : null}
        </div>
      ) : null}
    </form>
  )
}
