import { Link } from '@tanstack/react-router'
import { CircleCheck, CircleSlash, Clock, History } from 'lucide-react'
import { useState } from 'react'

import { Button } from '@/components/ui/button'
import { formatMoney } from '@/lib/format'

import { useProposalAction } from '../hooks/useCopilot'
import type { Proposal } from '../types'

import { AiError } from './AiReview'

// The server names the record; the client owns where it lives.
const PLACE = {
  goal: { to: '/goals', label: 'Open goals' },
  net_worth_item: { to: '/net-worth', label: 'Open net worth' },
  holding: { to: '/portfolio', label: 'Open portfolio' },
  plan: { to: '/plans', label: 'Open saved plans' },
  tax_plan: { to: '/tax', label: 'Open tax planner' },
} as const

const STATUS = {
  pending: { label: 'Waiting for you', icon: Clock },
  accepted: { label: 'Done', icon: CircleCheck },
  rejected: { label: 'Dismissed', icon: CircleSlash },
  stale: { label: 'Out of date', icon: History },
} satisfies Record<Proposal['status'], unknown>

const dateFmt = new Intl.DateTimeFormat('en-IN', {
  day: 'numeric',
  month: 'short',
  year: 'numeric',
  timeZone: 'UTC',
})
const numFmt = new Intl.NumberFormat('en-IN', { maximumFractionDigits: 2 })
const MONEY = /(amount|value|contribution|invested|salary|income|rent|interest|premium)$|^sec_/

function show(field: string, value: unknown, kind: Proposal['kind']): string {
  if (value === null || value === undefined || value === '') return '—'
  const s = String(value)
  if (field.endsWith('date') && /^\d{4}-\d{2}-\d{2}$/.test(s)) return dateFmt.format(new Date(s))
  const n = Number(s)
  if (!Number.isFinite(n) || typeof value === 'boolean') return s.replace(/_/g, ' ')
  if (MONEY.test(field) || (kind === 'tax_plan.save' && field !== 'regime')) return formatMoney(n)
  return numFmt.format(n)
}

/** A change the assistant suggested. Nothing happens until the person confirms it here. */
export function ProposalCard({ proposal }: { proposal: Proposal }) {
  const act = useProposalAction()
  // The latest word from the server: this card's own action, else what the conversation says.
  const p = act.data ?? proposal
  const status = STATUS[p.status]
  const place = PLACE[p.kind.split('.')[0] as keyof typeof PLACE]
  // Checked when the card appears; the server has the final say on confirm.
  const [now] = useState(() => Date.now())
  const expired = p.status === 'pending' && new Date(p.expires_at).getTime() < now
  const isNew = p.kind.endsWith('.create')

  return (
    <article
      aria-label={`Suggestion: ${p.title}`}
      className="grid gap-3 rounded-lg border border-l-4 border-l-primary bg-card p-4"
    >
      <div className="flex flex-wrap items-start justify-between gap-2">
        <p className="font-medium">{p.title}</p>
        <p className="flex items-center gap-1.5 text-sm text-muted-foreground">
          <status.icon className="size-4" aria-hidden />
          {expired ? 'Expired' : status.label}
        </p>
      </div>

      <table className="w-full text-sm">
        <caption className="sr-only">What would change</caption>
        <thead className="text-left text-xs text-muted-foreground">
          <tr>
            <th scope="col" className="py-1 pr-3 font-normal">
              Field
            </th>
            {isNew ? null : (
              <th scope="col" className="py-1 pr-3 text-right font-normal">
                Now
              </th>
            )}
            <th scope="col" className="py-1 text-right font-normal">
              {isNew ? 'Value' : 'Suggested'}
            </th>
          </tr>
        </thead>
        <tbody>
          {p.changes.map((c) => (
            <tr key={c.field} className="border-t">
              <th scope="row" className="py-1.5 pr-3 text-left font-normal">
                {c.label}
              </th>
              {isNew ? null : (
                <td className="num py-1.5 pr-3 text-right text-muted-foreground">
                  {show(c.field, c.before, p.kind)}
                </td>
              )}
              <td className="num py-1.5 text-right font-medium">
                {show(c.field, c.after, p.kind)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>

      {p.status === 'pending' && !expired ? (
        <div className="flex flex-wrap gap-2">
          <Button
            size="sm"
            disabled={act.isPending}
            onClick={() => act.mutate({ id: p.id, action: 'confirm' })}
          >
            {act.isPending && act.variables.action === 'confirm' ? 'Saving…' : 'Confirm'}
          </Button>
          <Button
            size="sm"
            variant="outline"
            disabled={act.isPending}
            onClick={() => act.mutate({ id: p.id, action: 'reject' })}
          >
            Dismiss
          </Button>
        </div>
      ) : null}
      {expired ? (
        <p className="text-sm text-muted-foreground">
          This suggestion has expired. Ask again for a fresh one.
        </p>
      ) : null}
      {p.status === 'stale' ? (
        <p className="text-sm text-muted-foreground">
          This changed after it was suggested, so it wasn’t applied. Ask again for a fresh one.
        </p>
      ) : null}
      {p.status === 'accepted' && place ? (
        <Link
          to={place.to}
          className="w-fit text-sm font-medium text-primary underline-offset-4 hover:underline"
        >
          {place.label}
        </Link>
      ) : null}
      <AiError error={act.error} />
    </article>
  )
}
