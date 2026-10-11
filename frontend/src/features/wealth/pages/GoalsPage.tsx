import { Link } from '@tanstack/react-router'
import { CircleAlert, CircleCheck, Clock, Flag, Plus } from 'lucide-react'
import { useState } from 'react'

import { Button } from '@/components/ui/button'
import { formatINR } from '@/lib/format'
import { cn } from '@/lib/utils'
import { ExplainPanel } from '@/features/ai/components/ExplainPanel'
import { WhatIfPanel } from '@/features/ai/components/WhatIfPanel'
import { Nudges } from '@/features/inbox/components/Nudges'

import { EntitySheet } from '../components/EntitySheet'
import { GoalForm } from '../components/GoalForm'
import { RowActions } from '../components/RowActions'
import { formatDate, formatPct } from '../format'
import { useDeleteGoal, useGoals, useTemplates } from '../hooks/useWealth'
import { GOAL_TYPE_LABEL, PRIORITY_LABEL } from '../labels'
import type { Goal, GoalStatus, GoalTemplate } from '../types'

const STATUS = {
  achieved: { label: 'Reached', icon: Flag, className: 'text-gain' },
  on_track: { label: 'On track', icon: CircleCheck, className: 'text-gain' },
  behind: { label: 'Behind', icon: CircleAlert, className: 'text-loss' },
  overdue: { label: 'Past its date', icon: Clock, className: 'text-loss' },
} satisfies Record<GoalStatus, unknown>

const RELATED = [
  { key: 'fire', label: 'When can I retire early?' },
  { key: 'emergency-fund', label: 'How big should my emergency fund be?' },
  { key: 'budget', label: 'Where does my money go each month?' },
  { key: 'debt-repayment', label: 'Which debt should I pay off first?' },
]

type Editing = { goal?: Goal; template?: GoalTemplate } | null

const plural = (n: number, word: string) => `${n} ${word}${n === 1 ? '' : 's'}`
const timeLeft = (months: number) => {
  const y = Math.floor(months / 12)
  const m = months % 12
  return [y ? plural(y, 'year') : '', m ? plural(m, 'month') : ''].filter(Boolean).join(' ')
}

export function GoalsPage() {
  const goals = useGoals()
  const templates = useTemplates()
  const remove = useDeleteGoal()
  const [editing, setEditing] = useState<Editing>(null)
  const close = () => setEditing(null)
  const unused = templates.filter((t) => !goals.some((g) => g.goal_type === t.goal_type))

  return (
    <div className="grid gap-10">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div className="grid max-w-prose gap-2">
          <h1 className="text-3xl font-semibold sm:text-4xl">Goals</h1>
          <p className="text-muted-foreground">
            What you’re saving for, when you need it, and whether what you put away each month will
            get you there.
          </p>
        </div>
        <Button onClick={() => setEditing({})}>
          <Plus aria-hidden />
          Add a goal
        </Button>
      </header>

      <Nudges area="goals" />

      {unused.length > 0 ? (
        <section aria-labelledby="goal-starters" className="grid gap-3">
          <h2 id="goal-starters" className="font-semibold">
            {goals.length ? 'Start another' : 'Start with a common goal'}
          </h2>
          <ul className="flex flex-wrap gap-2">
            {unused.map((t) => (
              <li key={t.key}>
                <Button variant="outline" size="sm" onClick={() => setEditing({ template: t })}>
                  {t.name}
                </Button>
              </li>
            ))}
          </ul>
        </section>
      ) : null}

      {goals.length === 0 ? (
        <p className="max-w-prose rounded-lg border border-dashed p-6 text-muted-foreground">
          No goals yet. Pick one above to start with sensible figures you can change, or add your
          own.
        </p>
      ) : (
        <ul className="grid gap-4">
          {goals.map((g) => (
            <GoalRow
              key={g.id}
              goal={g}
              onEdit={() => setEditing({ goal: g })}
              onDelete={() => remove.mutate({ id: g.id, name: g.name })}
              deleting={remove.isPending && remove.variables.id === g.id}
            />
          ))}
        </ul>
      )}

      <aside aria-labelledby="goal-related" className="grid gap-3 rounded-lg bg-muted/60 p-5">
        <h2 id="goal-related" className="font-semibold">
          Plan around your goals
        </h2>
        <ul className="grid gap-2 sm:grid-cols-2">
          {RELATED.map((r) => (
            <li key={r.key}>
              <Link
                to="/calculators/$key"
                params={{ key: r.key }}
                className="text-primary underline underline-offset-4"
              >
                {r.label}
              </Link>
            </li>
          ))}
        </ul>
      </aside>

      <EntitySheet
        open={editing !== null}
        onClose={close}
        title={editing?.goal ? `Edit ${editing.goal.name}` : 'Add a goal'}
        description={editing?.template?.description}
      >
        {editing ? (
          <GoalForm
            key={editing.goal?.id ?? editing.template?.key ?? 'new'}
            goal={editing.goal}
            template={editing.template}
            onDone={close}
          />
        ) : null}
      </EntitySheet>
    </div>
  )
}

function GoalRow({
  goal: g,
  onEdit,
  onDelete,
  deleting,
}: {
  goal: Goal
  onEdit: () => void
  onDelete: () => void
  deleting: boolean
}) {
  const status = STATUS[g.status]
  const target = Number(g.target_amount)
  const saved = Math.min(Number(g.progress_pct), 100)
  const projected = Math.min((Number(g.projected_value) / target) * 100, 100)
  const open = g.status === 'behind' || g.status === 'on_track'

  return (
    <li className="grid gap-4 rounded-lg border bg-card p-5">
      <div className="flex items-start gap-3">
        <div className="grid min-w-0 flex-1 gap-0.5">
          <h3 className="truncate text-lg font-semibold">{g.name}</h3>
          <p className="text-sm text-muted-foreground">
            {GOAL_TYPE_LABEL[g.goal_type]}, {PRIORITY_LABEL[g.priority].toLowerCase()} priority
          </p>
        </div>
        <span className={cn('flex items-center gap-1.5 text-sm font-medium', status.className)}>
          <status.icon className="size-4" aria-hidden />
          {status.label}
        </span>
        <RowActions name={g.name} onEdit={onEdit} onDelete={onDelete} deleting={deleting} />
      </div>

      <div className="grid gap-2">
        <div className="flex flex-wrap items-baseline justify-between gap-x-4 text-sm">
          <span>
            <span className="num font-semibold">{formatINR(g.current_amount)}</span>
            <span className="text-muted-foreground"> saved of </span>
            <span className="num font-semibold">{formatINR(g.target_amount)}</span>
          </span>
          <span className="text-muted-foreground">
            by {formatDate(g.target_date)}
            {g.months_left > 0 ? `, ${timeLeft(g.months_left)} away` : ''}
          </span>
        </div>
        <div
          role="progressbar"
          aria-label={`${g.name}: saved so far`}
          aria-valuemin={0}
          aria-valuemax={100}
          aria-valuenow={Math.round(saved)}
          className="relative h-2.5 overflow-hidden rounded-full bg-muted"
        >
          {open ? (
            // Where the current pace gets you, behind what's saved already.
            <div
              className="absolute inset-y-0 left-0 rounded-full bg-chart-4/60"
              style={{ width: `${projected}%` }}
            />
          ) : null}
          <div
            className="absolute inset-y-0 left-0 rounded-full bg-primary"
            style={{ width: `${saved}%` }}
          />
        </div>
      </div>

      {open ? (
        <p className="text-sm text-muted-foreground">
          At {formatINR(g.monthly_contribution)} a month and {formatPct(g.assumed_return_pct)} a
          year you’ll have about{' '}
          <span className="num font-medium text-foreground">{formatINR(g.projected_value)}</span>.{' '}
          {g.status === 'behind' ? (
            <>
              Put away{' '}
              <span className="num font-medium text-foreground">
                {formatINR(g.required_monthly)}
              </span>{' '}
              a month to close the{' '}
              <span className="num font-medium text-foreground">{formatINR(g.shortfall)}</span> gap.
            </>
          ) : (
            'That’s enough.'
          )}
        </p>
      ) : g.status === 'overdue' ? (
        <p className="text-sm text-muted-foreground">
          The date has passed with{' '}
          <span className="num font-medium text-foreground">{formatINR(g.shortfall)}</span> still to
          go. Move the date or mark what you have.
        </p>
      ) : null}
      <ExplainPanel subject={{ kind: 'goal', id: g.id }} what="this goal" />
      <WhatIfPanel subject={{ kind: 'goal', id: g.id }} example="e.g. What if I retire at 57?" />
    </li>
  )
}
