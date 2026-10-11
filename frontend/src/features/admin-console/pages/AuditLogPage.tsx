import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { useState } from 'react'

import { NativeSelect } from '@/components/shared/NativeSelect'
import { Pager } from '@/components/shared/Pager'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { TenantPicker } from '@/features/admin-tenants/components/TenantPicker'
import { useDebounced } from '@/hooks/useDebounced'
import { ApiError } from '@/lib/api/client'
import { formatDateTime } from '@/lib/format'
import { cn } from '@/lib/utils'

import { actionOptions } from '../audit'
import { Actor } from '../components/Actor'
import { AuditAsk } from '../components/AuditAsk'
import { auditActionsQuery, auditQuery } from '../hooks/useAdminConsole'
import { AUDIT_PAGE_SIZE } from '../services/admin-console.api'
import type { AuditRow } from '../types'

export function AuditLogPage() {
  const [tenant, setTenant] = useState<string>()
  const [action, setAction] = useState('')
  const [actor, setActor] = useState('')
  const [ref, setRef] = useState('')
  const [start, setStart] = useState('')
  const [end, setEnd] = useState('')
  const [page, setPage] = useState(0)
  const filters = {
    tenant,
    action,
    actor: useDebounced(actor.trim(), 300),
    ref: useDebounced(ref.trim(), 300),
    start,
    end,
    page,
  }
  const actions = useQuery(auditActionsQuery(tenant))
  const { data, error, isError, isPlaceholderData } = useQuery({
    ...auditQuery(filters),
    placeholderData: keepPreviousData,
  })
  const options = actionOptions(actions.data ?? [])
  // A prefix the AI chose may be narrower than the per-area ones listed.
  if (action && !options.some((o) => o.value === action))
    options.push({ value: action, label: action })
  // Every filter change starts again from the first page.
  const set =
    <T,>(fn: (v: T) => void) =>
    (v: T) => {
      fn(v)
      setPage(0)
    }

  return (
    <div className="grid gap-6">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-3xl font-semibold">Audit log</h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Sign-ins, admin changes and money movements, newest first. Entries can’t be edited or
            deleted. Days follow India time.
          </p>
        </div>
        <TenantPicker value={tenant} emptyLabel="All tenants" onChange={set(setTenant)} />
      </header>

      <AuditAsk
        onFilters={(f) => {
          setAction(f.action ?? '')
          setActor(f.actor ?? '')
          setRef('')
          setStart(f.start ?? '')
          setEnd(f.end ?? '')
          setPage(0)
        }}
      />

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
        <NativeSelect
          label="Event"
          emptyLabel="Every event"
          options={options}
          value={action}
          onChange={(e) => set(setAction)(e.target.value)}
        />
        <div className="grid gap-1.5">
          <Label htmlFor="audit-actor">Done by (email)</Label>
          <Input
            id="audit-actor"
            type="search"
            value={actor}
            onChange={(e) => set(setActor)(e.target.value)}
          />
        </div>
        <div className="grid gap-1.5">
          <Label htmlFor="audit-ref">Record or request ID</Label>
          <Input
            id="audit-ref"
            type="search"
            spellCheck={false}
            value={ref}
            onChange={(e) => set(setRef)(e.target.value)}
          />
        </div>
        <div className="grid gap-1.5">
          <Label htmlFor="audit-start">From</Label>
          <Input
            id="audit-start"
            type="date"
            value={start}
            max={end || undefined}
            onChange={(e) => set(setStart)(e.target.value)}
          />
        </div>
        <div className="grid gap-1.5">
          <Label htmlFor="audit-end">To</Label>
          <Input
            id="audit-end"
            type="date"
            value={end}
            min={start || undefined}
            onChange={(e) => set(setEnd)(e.target.value)}
          />
        </div>
      </div>

      {isError ? (
        <p role="alert" className="text-destructive">
          {error instanceof ApiError && error.code === 'invalid_range'
            ? error.message
            : 'Couldn’t load the audit log. Refresh the page to try again.'}
        </p>
      ) : (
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
                  When
                </th>
                <th scope="col" className="px-4 py-3 font-medium">
                  Event
                </th>
                <th scope="col" className="px-4 py-3 font-medium">
                  Done by
                </th>
                <th scope="col" className="px-4 py-3 font-medium">
                  Details
                </th>
              </tr>
            </thead>
            <tbody className="divide-y">
              {!data ? null : data.items.length === 0 ? (
                <tr>
                  <td colSpan={4} className="px-4 py-8 text-center text-muted-foreground">
                    Nothing matches these filters.
                  </td>
                </tr>
              ) : (
                data.items.map((r) => <AuditLine key={r.id} row={r} />)
              )}
            </tbody>
          </table>
        </div>
      )}
      <Pager page={page} total={data?.total ?? 0} size={AUDIT_PAGE_SIZE} onPage={setPage} />
    </div>
  )
}

function AuditLine({ row }: { row: AuditRow }) {
  const extra = {
    ...(row.entity_type ? { record: `${row.entity_type} ${row.entity_id ?? ''}`.trim() } : {}),
    ...(row.data ?? {}),
    ...(row.ip ? { ip: row.ip } : {}),
    ...(row.request_id ? { request: row.request_id } : {}),
  }
  return (
    <tr className="align-top">
      <td className="num px-4 py-3 whitespace-nowrap">{formatDateTime(row.created_at)}</td>
      <td className="px-4 py-3 font-mono text-xs whitespace-nowrap">{row.action}</td>
      <td className="px-4 py-3">
        <Actor row={row} />
      </td>
      <td className="px-4 py-3">
        {Object.keys(extra).length ? (
          <details>
            <summary className="cursor-pointer text-primary">Show</summary>
            <dl className="mt-2 grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-xs">
              {Object.entries(extra).map(([k, v]) => (
                <div key={k} className="contents">
                  <dt className="text-muted-foreground">{k}</dt>
                  <dd className="font-mono break-all">
                    {typeof v === 'string' ? v : JSON.stringify(v)}
                  </dd>
                </div>
              ))}
            </dl>
          </details>
        ) : (
          <span className="text-muted-foreground">None</span>
        )}
      </td>
    </tr>
  )
}
