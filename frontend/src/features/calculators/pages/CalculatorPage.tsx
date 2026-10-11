import { useSuspenseQuery } from '@tanstack/react-query'
import { Link, getRouteApi, useRouterState } from '@tanstack/react-router'
import { ArrowLeft, RotateCcw } from 'lucide-react'
import { useState } from 'react'

import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { ApiError } from '@/lib/api/client'
import { ExplainPanel } from '@/features/ai/components/ExplainPanel'
import { WhatIfPanel } from '@/features/ai/components/WhatIfPanel'
import { usePageSubject } from '@/features/ai/hooks/usePageSubject'

import { CalculatorForm } from '../components/CalculatorForm'
import { ResultView } from '../components/ResultView'
import { SavePlan } from '../components/SavePlan'
import { fieldErrors, planQuery, useCalculation, useCalculator } from '../hooks/useCalculators'
import type { CalculatorInfo, Inputs, Plan } from '../types'

const route = getRouteApi('/_app/calculators/$key')

export function CalculatorPage() {
  const { key } = route.useParams()
  const { plan } = route.useSearch()
  const calc = useCalculator(key)
  const prefill = useRouterState({ select: (s) => s.location.state.prefill })
  if (!calc) return null // the route loader turns an unknown key into a 404
  // Keyed so opening another plan (or a fresh calculator) starts from its own inputs.
  return plan ? (
    <WithPlan key={plan} calc={calc} planId={plan} />
  ) : (
    <Workspace key={key} calc={calc} prefill={prefill} />
  )
}

function WithPlan({ calc, planId }: { calc: CalculatorInfo; planId: string }) {
  const plan = useSuspenseQuery(planQuery(planId)).data
  return <Workspace calc={calc} plan={plan} />
}

function Workspace({
  calc,
  plan,
  prefill,
}: {
  calc: CalculatorInfo
  plan?: Plan
  prefill?: Inputs
}) {
  const [inputs, setInputs] = useState<Inputs>(
    () => plan?.inputs ?? { ...calc.defaults, ...prefill },
  )
  const calculation = useCalculation(calc.key, inputs)
  const { data, error, isPlaceholderData, isFetching } = calculation
  const errors = fieldErrors(error)
  const subject = data && !error ? ({ kind: 'calculator', id: calc.key, inputs } as const) : null
  usePageSubject(subject, `this ${calc.name.toLowerCase()} calculation`)
  const problem =
    error instanceof ApiError && error.code === 'calculation_error'
      ? error.message
      : error
        ? Object.keys(errors).length > 0
          ? 'Fix the highlighted inputs to see your results.'
          : 'Results didn’t load. Check your connection and try again.'
        : null

  return (
    <div className="grid gap-8">
      <header className="grid gap-3">
        <Link
          to="/calculators"
          className="inline-flex w-fit items-center gap-1.5 text-sm text-muted-foreground hover:text-foreground"
        >
          <ArrowLeft className="size-4" aria-hidden />
          All calculators
        </Link>
        <div className="max-w-prose">
          <h1 className="text-3xl font-semibold sm:text-4xl">{plan?.name ?? calc.name}</h1>
          <p className="mt-2 text-muted-foreground">{plan?.description || calc.summary}</p>
        </div>
      </header>

      <div className="grid items-start gap-10 lg:grid-cols-[minmax(0,20rem)_minmax(0,1fr)]">
        <section aria-labelledby="inputs-heading" className="grid gap-5">
          <div className="flex items-center justify-between gap-3">
            <h2 id="inputs-heading" className="text-lg font-semibold">
              Your numbers
            </h2>
            <Button
              variant="ghost"
              size="sm"
              className="text-muted-foreground"
              onClick={() => setInputs(plan?.inputs ?? calc.defaults)}
            >
              <RotateCcw aria-hidden />
              {plan ? 'Undo changes' : 'Reset'}
            </Button>
          </div>
          <CalculatorForm
            fields={calc.fields}
            values={inputs}
            errors={errors}
            onChange={setInputs}
          />
        </section>

        <section
          aria-labelledby="results-heading"
          className="grid gap-6 rounded-xl border bg-card p-5 sm:p-7"
        >
          <h2 id="results-heading" className="sr-only">
            Results
          </h2>
          {problem ? (
            <p role="alert" className="text-muted-foreground">
              {problem}
            </p>
          ) : data ? (
            <>
              <ResultView result={data} stale={isPlaceholderData || isFetching} />
              {subject && !isPlaceholderData ? (
                <>
                  <ExplainPanel subject={subject} what="these results" />
                  <WhatIfPanel subject={subject} example="e.g. What if the rate is 9%?" />
                </>
              ) : null}
            </>
          ) : (
            <div className="grid gap-4" aria-busy>
              <Skeleton className="h-14 w-2/3" />
              <Skeleton className="h-20 w-full" />
              <Skeleton className="h-64 w-full" />
            </div>
          )}
          <SavePlan
            calc={calc}
            plan={plan}
            inputs={inputs}
            disabled={!data || !!error}
            onSaved={setInputs}
          />
        </section>
      </div>
    </div>
  )
}
