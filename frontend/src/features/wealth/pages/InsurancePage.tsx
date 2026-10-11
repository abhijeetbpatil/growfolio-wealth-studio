import { Link } from '@tanstack/react-router'
import { CircleAlert, CircleCheck, Plus } from 'lucide-react'
import { useState } from 'react'

import { Button } from '@/components/ui/button'
import { formatINR } from '@/lib/format'
import { cn } from '@/lib/utils'
import { ExplainPanel } from '@/features/ai/components/ExplainPanel'
import { Nudges } from '@/features/inbox/components/Nudges'
import { usePageSubject } from '@/features/ai/hooks/usePageSubject'

import { EntitySheet } from '../components/EntitySheet'
import { PolicyForm } from '../components/PolicyForm'
import { RowActions } from '../components/RowActions'
import { formatDate, formatPct } from '../format'
import { useDeletePolicy, useInsurance } from '../hooks/useWealth'
import { POLICY_TYPE_LABEL } from '../labels'
import type { Cover, Policy } from '../types'

const RENEWAL: Record<Policy['renewal_status'], { label: string; className: string }> = {
  upcoming: { label: 'Not started', className: 'text-muted-foreground' },
  active: { label: 'Active', className: 'text-gain' },
  due: { label: 'Renew soon', className: 'text-loss' },
  expired: { label: 'Lapsed', className: 'text-loss' },
}

export function InsurancePage() {
  usePageSubject({ kind: 'insurance' }, 'your insurance cover')
  const ins = useInsurance()
  const remove = useDeletePolicy()
  const [editing, setEditing] = useState<Policy | 'new' | null>(null)
  const close = () => setEditing(null)
  const needsProfile = ins.cover.some(
    (c) => c.status === 'no_target' && c.policy_type !== 'vehicle',
  )

  return (
    <div className="grid gap-10">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div className="grid max-w-prose gap-2">
          <h1 className="text-3xl font-semibold sm:text-4xl">Insurance</h1>
          <p className="text-muted-foreground">
            Whether your cover would hold up if something went wrong, and when each policy is up for
            renewal.
          </p>
        </div>
        <Button onClick={() => setEditing('new')}>
          <Plus aria-hidden />
          Add a policy
        </Button>
      </header>

      <Nudges area="insurance" />

      <ExplainPanel subject={{ kind: 'insurance' }} what="my cover" />

      <section aria-labelledby="ins-cover" className="grid gap-4">
        <h2 id="ins-cover" className="text-lg font-semibold">
          Are you covered enough?
        </h2>
        {needsProfile ? (
          <p className="max-w-prose text-sm text-muted-foreground">
            Add your income, dependents and city to your{' '}
            <Link to="/profile" className="text-primary underline underline-offset-4">
              profile
            </Link>{' '}
            to see how much cover you need.
          </p>
        ) : null}
        <ul className="grid gap-4 sm:grid-cols-2">
          {ins.cover.map((c) => (
            <CoverCard key={c.policy_type} cover={c} />
          ))}
        </ul>
      </section>

      <section aria-labelledby="ins-policies" className="grid gap-3">
        <div className="flex flex-wrap items-baseline justify-between gap-2">
          <h2 id="ins-policies" className="text-lg font-semibold">
            Your policies
          </h2>
          {ins.policies.length ? (
            <p className="text-sm text-muted-foreground">
              Premiums{' '}
              <span className="num font-medium text-foreground">
                {formatINR(ins.annual_premium)}
              </span>{' '}
              a year
            </p>
          ) : null}
        </div>
        {ins.policies.length === 0 ? (
          <p className="max-w-prose rounded-lg border border-dashed p-6 text-muted-foreground">
            No policies yet. Add your term, health, accident and vehicle cover, including any from
            your employer.
          </p>
        ) : (
          <ul className="divide-y rounded-lg border bg-card">
            {ins.policies.map((p) => {
              const renewal = RENEWAL[p.renewal_status]
              const title = p.plan_name ? `${p.insurer} ${p.plan_name}` : p.insurer
              return (
                <li key={p.id} className="flex items-center gap-3 py-3 pr-2 pl-5">
                  <div className="grid min-w-0 flex-1 gap-0.5">
                    <span className="truncate font-medium">{title}</span>
                    <span className="truncate text-sm text-muted-foreground">
                      {POLICY_TYPE_LABEL[p.policy_type]},{' '}
                      <span className="num">{formatINR(p.annual_premium)}</span> a year
                    </span>
                    <span className={cn('text-sm font-medium', renewal.className)}>
                      {renewal.label}
                      {p.end_date ? (
                        <span className="font-normal text-muted-foreground">
                          {p.renewal_status === 'expired' ? ', ended ' : ', renews '}
                          {formatDate(p.end_date)}
                          {p.renewal_status === 'due' && p.days_to_renewal !== null
                            ? ` (${p.days_to_renewal === 0 ? 'today' : `in ${p.days_to_renewal} days`})`
                            : ''}
                        </span>
                      ) : null}
                    </span>
                  </div>
                  <span className="num font-medium">{formatINR(p.sum_insured)}</span>
                  <RowActions
                    name={title}
                    onEdit={() => setEditing(p)}
                    onDelete={() => remove.mutate({ id: p.id, name: title })}
                    deleting={remove.isPending && remove.variables.id === p.id}
                  />
                </li>
              )
            })}
          </ul>
        )}
      </section>

      <p className="text-sm text-muted-foreground">
        For a fuller estimate based on your loans and goals, try the{' '}
        <Link
          to="/calculators/$key"
          params={{ key: 'insurance-needs' }}
          className="text-primary underline underline-offset-4"
        >
          insurance needs calculator
        </Link>
        .
      </p>

      <EntitySheet
        open={editing !== null}
        onClose={close}
        title={editing && editing !== 'new' ? `Edit ${editing.insurer}` : 'Add a policy'}
      >
        {editing ? (
          <PolicyForm
            key={editing === 'new' ? 'new' : editing.id}
            policy={editing === 'new' ? undefined : editing}
            onDone={close}
          />
        ) : null}
      </EntitySheet>
    </div>
  )
}

function CoverCard({ cover: c }: { cover: Cover }) {
  const pct = c.coverage_pct === null ? null : Math.min(Number(c.coverage_pct), 100)
  const enough = c.status === 'adequate'
  const Icon = enough ? CircleCheck : CircleAlert
  return (
    <li className="grid content-start gap-3 rounded-lg border bg-card p-5">
      <div className="flex items-center justify-between gap-3">
        <h3 className="font-semibold">{POLICY_TYPE_LABEL[c.policy_type]}</h3>
        {c.status === 'no_target' ? null : (
          <span
            className={cn(
              'flex items-center gap-1.5 text-sm font-medium',
              enough ? 'text-gain' : 'text-loss',
            )}
          >
            <Icon className="size-4" aria-hidden />
            {enough ? 'Enough' : c.status === 'none' ? 'No cover' : 'Short'}
          </span>
        )}
      </div>
      <p className="text-sm">
        <span className="num font-semibold">{formatINR(c.existing)}</span>
        {c.recommended ? (
          <>
            <span className="text-muted-foreground"> of </span>
            <span className="num font-semibold">{formatINR(c.recommended)}</span>
            <span className="text-muted-foreground"> suggested</span>
          </>
        ) : (
          <span className="text-muted-foreground"> in force</span>
        )}
      </p>
      {pct !== null ? (
        <div
          role="progressbar"
          aria-label={`${POLICY_TYPE_LABEL[c.policy_type]} cover against suggested`}
          aria-valuemin={0}
          aria-valuemax={100}
          aria-valuenow={Math.round(pct)}
          aria-valuetext={formatPct(c.coverage_pct)}
          className="h-2 overflow-hidden rounded-full bg-muted"
        >
          <div className="h-full rounded-full bg-primary" style={{ width: `${pct}%` }} />
        </div>
      ) : null}
      {c.gap && Number(c.gap) > 0 ? (
        <p className="text-sm">
          Add about <span className="num font-semibold">{formatINR(c.gap)}</span> of cover.
        </p>
      ) : null}
      <p className="text-sm text-muted-foreground">{c.basis}</p>
    </li>
  )
}
