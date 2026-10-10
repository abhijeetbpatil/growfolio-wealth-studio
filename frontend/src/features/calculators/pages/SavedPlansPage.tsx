import { useSuspenseQuery } from '@tanstack/react-query'
import { Link } from '@tanstack/react-router'
import { Trash2 } from 'lucide-react'

import { Button } from '@/components/ui/button'

import { plansQuery, useCatalogue, useDeletePlan } from '../hooks/useCalculators'

const date = new Intl.DateTimeFormat('en-IN', { day: 'numeric', month: 'short', year: 'numeric' })

export function SavedPlansPage() {
  const plans = useSuspenseQuery(plansQuery).data
  const names = new Map(useCatalogue().map((c) => [c.key, c.name]))
  const remove = useDeletePlan()

  return (
    <div className="grid gap-8">
      <header className="max-w-prose">
        <h1 className="text-3xl font-semibold sm:text-4xl">Saved plans</h1>
        <p className="mt-2 text-muted-foreground">
          Plans keep your inputs. Open one to see its results with today’s figures, change it, or
          save a variation.
        </p>
      </header>

      {plans.length === 0 ? (
        <div className="max-w-prose rounded-lg border bg-card p-6">
          <p>
            You haven’t saved a plan yet. Run any calculator and choose{' '}
            <span className="font-medium">Save this plan</span> to keep it here.
          </p>
          <Button asChild className="mt-4">
            <Link to="/calculators">Browse calculators</Link>
          </Button>
        </div>
      ) : (
        <ul className="divide-y overflow-hidden rounded-lg border bg-card">
          {plans.map((p) => (
            <li key={p.id} className="flex items-center gap-3 pr-3">
              <Link
                to="/calculators/$key"
                params={{ key: p.calculator }}
                search={{ plan: p.id }}
                className="grid min-w-0 flex-1 gap-0.5 px-5 py-4 hover:bg-accent focus-visible:bg-accent focus-visible:outline-none"
              >
                <span className="truncate font-semibold">{p.name}</span>
                <span className="text-sm text-muted-foreground">
                  {names.get(p.calculator) ?? p.calculator}, updated{' '}
                  {date.format(new Date(p.updated_at))}
                </span>
                {p.description ? (
                  <span className="truncate text-sm text-muted-foreground">{p.description}</span>
                ) : null}
              </Link>
              <Button
                variant="ghost"
                size="icon"
                aria-label={`Delete ${p.name}`}
                disabled={remove.isPending && remove.variables.id === p.id}
                onClick={() => {
                  if (window.confirm(`Delete “${p.name}”? This can’t be undone.`))
                    remove.mutate({ id: p.id, name: p.name })
                }}
              >
                <Trash2 aria-hidden />
              </Button>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
