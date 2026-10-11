import { zodResolver } from '@hookform/resolvers/zod'
import { getRouteApi, Link, useNavigate } from '@tanstack/react-router'
import { LoaderCircle } from 'lucide-react'
import { useState } from 'react'
import { useForm, useWatch } from 'react-hook-form'

import { FormError } from '@/components/shared/FormError'
import { NativeSelect } from '@/components/shared/NativeSelect'
import { Button } from '@/components/ui/button'
import { ApiError } from '@/lib/api/client'
import { applyServerErrors } from '@/lib/errors'

import { formatDate } from '@/features/wealth/format'
import { isoDay } from '@/features/wealth/forms'
import { ExplainPanel } from '@/features/ai/components/ExplainPanel'
import { WhatIfPanel } from '@/features/ai/components/WhatIfPanel'
import { Nudges } from '@/features/inbox/components/Nudges'
import { usePageSubject } from '@/features/ai/hooks/usePageSubject'

import { Breakdown } from '../components/Breakdown'
import { RegimeChoice } from '../components/RegimeChoice'
import { AdvanceTaxSchedule, Recommendations } from '../components/Suggestions'
import { TaxInputsForm } from '../components/TaxInputsForm'
import { FIELDS, schema, toBody, toForm, type Values } from '../form'
import {
  useDeleteTaxPlan,
  useLiveReport,
  useSaveTaxPlan,
  useTaxPlan,
  useYears,
} from '../hooks/useTax'
import type { TaxPlan, TaxYear } from '../types'

const route = getRouteApi('/_app/tax')

/** The year shown: the one in the URL, else the current one. The loader has checked it exists. */
function useSelectedYear() {
  const years = useYears()
  const { fy } = route.useSearch()
  const year = years.find((y) => y.code === fy) ?? years.find((y) => y.is_current) ?? years[0]!
  return { years, year }
}

export function TaxPlannerPage() {
  const { years, year } = useSelectedYear()
  const plan = useTaxPlan(year.code)
  usePageSubject({ kind: 'tax', id: year.code }, 'your income tax')
  const navigate = useNavigate()

  return (
    <div className="grid gap-8">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div className="grid max-w-prose gap-2">
          <h1 className="text-3xl font-semibold sm:text-4xl">Income tax</h1>
          <p className="text-muted-foreground">
            Your tax under both regimes, what would bring it down, and when advance tax is due.
          </p>
        </div>
        <div className="w-44">
          <NativeSelect
            label="Financial year"
            emptyLabel={null}
            options={years.map((y) => ({ value: y.code, label: y.label }))}
            value={year.code}
            onChange={(e) => navigate({ to: '/tax', search: { fy: e.target.value } })}
          />
        </div>
      </header>

      <Nudges area="tax" />

      <ExplainPanel subject={{ kind: 'tax', id: year.code }} what="my tax" />
      <WhatIfPanel
        subject={{ kind: 'tax', id: year.code }}
        example="e.g. What if I add ₹50k to NPS?"
      />
      {/* A fresh form per year and per save, so it always starts from what the server holds. */}
      <Planner key={`${plan.financial_year}:${plan.updated_at ?? 'new'}`} plan={plan} year={year} />
    </div>
  )
}

function Planner({ plan, year }: { plan: TaxPlan; year: TaxYear }) {
  const save = useSaveTaxPlan()
  const clear = useDeleteTaxPlan()
  const [formError, setFormError] = useState<string | null>(null)
  const form = useForm<Values, unknown, ReturnType<typeof schema.parse>>({
    resolver: zodResolver(schema),
    defaultValues: toForm(plan.regime, plan.inputs),
    mode: 'onTouched',
  })
  const { control, handleSubmit, setError, register, formState } = form

  const values = useWatch({ control })
  const parsed = schema.safeParse(values)
  const live = useLiveReport(plan, parsed.success ? toBody(parsed.data) : null)
  const report = live.data ?? plan.report

  const onSubmit = handleSubmit((v) => {
    setFormError(null)
    save.mutate(
      { fy: plan.financial_year, body: toBody(v) },
      { onError: (err) => setFormError(applyServerErrors(err, setError, FIELDS)) },
    )
  })

  return (
    <form onSubmit={onSubmit} noValidate className="grid gap-10">
      <div className="grid items-start gap-8 lg:grid-cols-[minmax(0,1fr)_minmax(0,26rem)]">
        <div className="grid gap-4">
          <p className="max-w-prose text-sm text-muted-foreground">
            {plan.saved && plan.updated_at ? (
              <>Saved {formatDate(isoDay(new Date(plan.updated_at)))}. </>
            ) : (
              <>
                Started from your{' '}
                <Link to="/profile" className="text-primary underline underline-offset-4">
                  profile
                </Link>
                ; nothing is saved until you save it.{' '}
              </>
            )}
            Rules for {year.label} under the {year.statute}. An estimate to plan with, not a filing.
          </p>
          <TaxInputsForm form={form} year={year} />
        </div>

        <div className="grid gap-6 lg:sticky lg:top-6">
          <RegimeChoice report={report} radio={register('regime')} />
          {live.error ? (
            <FormError
              message={
                live.error instanceof ApiError
                  ? live.error.message
                  : 'Could not work out your tax. Check your connection and try again.'
              }
            />
          ) : null}
          <FormError message={formError} />
          <div className="flex flex-wrap items-center gap-2">
            <Button type="submit" disabled={save.isPending || (plan.saved && !formState.isDirty)}>
              {save.isPending ? 'Saving…' : plan.saved ? 'Save changes' : 'Save plan'}
            </Button>
            {plan.saved ? (
              <Button
                type="button"
                variant="ghost"
                disabled={clear.isPending}
                onClick={() => {
                  if (window.confirm(`Clear your saved plan for ${year.label}?`))
                    clear.mutate(plan.financial_year)
                }}
              >
                Start over
              </Button>
            ) : null}
            <p aria-live="polite" className="text-sm text-muted-foreground">
              {!parsed.success ? (
                'Fix the highlighted fields to update these figures.'
              ) : live.isFetching ? (
                <span className="flex items-center gap-1.5">
                  <LoaderCircle
                    className="size-4 animate-spin motion-reduce:animate-none"
                    aria-hidden
                  />
                  Updating
                </span>
              ) : null}
            </p>
          </div>
          <Recommendations items={report.recommendations} />
        </div>
      </div>

      <div className="grid items-start gap-10 lg:grid-cols-[minmax(0,1fr)_minmax(0,26rem)]">
        <Breakdown report={report} />
        <AdvanceTaxSchedule advance={report.advance_tax} />
      </div>
    </form>
  )
}
