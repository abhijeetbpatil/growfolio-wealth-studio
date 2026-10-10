import { useNavigate } from '@tanstack/react-router'
import { useState, type FormEvent } from 'react'

import { FormField } from '@/components/shared/FormField'
import { Button } from '@/components/ui/button'

import { useCreatePlan, useUpdatePlan } from '../hooks/useCalculators'
import type { CalculatorInfo, Inputs, Plan } from '../types'

type Props = {
  calc: CalculatorInfo
  plan?: Plan
  inputs: Inputs
  disabled: boolean
  /** Receives the inputs as the server stored them ("20" typed becomes 20). */
  onSaved: (inputs: Inputs) => void
}

/** Save the current inputs as a new plan, or save changes to the plan that was opened. */
export function SavePlan({ calc, plan, inputs, disabled, onSaved }: Props) {
  const [naming, setNaming] = useState(false)
  const update = useUpdatePlan()
  const changed = plan !== undefined && JSON.stringify(inputs) !== JSON.stringify(plan.inputs)

  if (naming) return <NameForm calc={calc} inputs={inputs} onDone={() => setNaming(false)} />

  return (
    <div className="flex flex-wrap items-center gap-3 border-t pt-5">
      {plan ? (
        <>
          <p className="mr-auto text-sm text-muted-foreground">
            Saved plan: <span className="font-medium text-foreground">{plan.name}</span>
            {changed ? ' (unsaved changes)' : null}
          </p>
          <Button
            disabled={disabled || !changed || update.isPending}
            onClick={() =>
              update.mutate(
                { id: plan.id, body: { inputs } },
                { onSuccess: (saved) => onSaved(saved.inputs) },
              )
            }
          >
            {update.isPending ? 'Saving…' : 'Save changes'}
          </Button>
          <Button variant="outline" disabled={disabled} onClick={() => setNaming(true)}>
            Save as a new plan
          </Button>
        </>
      ) : (
        <Button disabled={disabled} onClick={() => setNaming(true)}>
          Save this plan
        </Button>
      )}
    </div>
  )
}

function NameForm({
  calc,
  inputs,
  onDone,
}: {
  calc: CalculatorInfo
  inputs: Inputs
  onDone: () => void
}) {
  const create = useCreatePlan()
  const navigate = useNavigate()
  const [name, setName] = useState(calc.name)
  const [description, setDescription] = useState('')
  const [error, setError] = useState<string>()

  function submit(e: FormEvent) {
    e.preventDefault()
    if (!name.trim()) return setError('Give the plan a name')
    create.mutate(
      {
        calculator: calc.key,
        name: name.trim(),
        description: description.trim() || null,
        inputs,
      },
      {
        onSuccess: (plan) => {
          onDone()
          void navigate({
            to: '/calculators/$key',
            params: { key: calc.key },
            search: { plan: plan.id },
            replace: true,
          })
        },
      },
    )
  }

  return (
    <form onSubmit={submit} className="grid gap-4 border-t pt-5" noValidate>
      <FormField
        label="Plan name"
        value={name}
        maxLength={120}
        error={error}
        autoFocus
        onChange={(e) => {
          setName(e.target.value)
          setError(undefined)
        }}
      />
      <FormField
        label="Note (optional)"
        hint="What this plan is for, so you recognise it later."
        value={description}
        maxLength={1000}
        onChange={(e) => setDescription(e.target.value)}
      />
      <div className="flex gap-3">
        <Button type="submit" disabled={create.isPending}>
          {create.isPending ? 'Saving…' : 'Save plan'}
        </Button>
        <Button type="button" variant="ghost" onClick={onDone}>
          Cancel
        </Button>
      </div>
    </form>
  )
}
