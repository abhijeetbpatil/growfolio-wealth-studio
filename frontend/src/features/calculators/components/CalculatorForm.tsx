import { Plus, Trash2 } from 'lucide-react'
import { useId } from 'react'

import { FormField } from '@/components/shared/FormField'
import { NativeSelect } from '@/components/shared/NativeSelect'
import { Button } from '@/components/ui/button'

import type { FieldErrors, FieldSpec, Inputs } from '../types'

const UNIT: Record<NonNullable<FieldSpec['unit']>, string | null> = {
  inr: '₹',
  pct: '%',
  years: 'years',
  months: 'months',
  age: null, // the label already says "age"
}

const labelOf = (f: FieldSpec) => {
  const unit = f.unit ? UNIT[f.unit] : null
  return unit ? `${f.label} (${unit})` : f.label
}

function blankItem(fields: FieldSpec[]): Inputs {
  return Object.fromEntries(
    fields.map((f) => [
      f.name,
      f.type === 'boolean' ? false : f.type === 'enum' ? (f.options?.[0]?.value ?? '') : '',
    ]),
  )
}

type Props = {
  fields: FieldSpec[]
  values: Inputs
  errors: FieldErrors
  onChange: (values: Inputs) => void
}

/** Renders any calculator's inputs from its catalogue field specs. */
export function CalculatorForm({ fields, values, errors, onChange }: Props) {
  return (
    <div className="grid gap-5">
      {errors[''] ? (
        <p role="alert" className="rounded-md bg-destructive/10 p-3 text-sm text-destructive">
          {errors['']}
        </p>
      ) : null}
      {fields.map((f) => (
        <Field
          key={f.name}
          spec={f}
          path={f.name}
          value={values[f.name]}
          errors={errors}
          onChange={(v) => onChange({ ...values, [f.name]: v })}
        />
      ))}
    </div>
  )
}

type FieldProps = {
  spec: FieldSpec
  path: string
  value: unknown
  errors: FieldErrors
  onChange: (value: unknown) => void
}

function Field({ spec, path, value, errors, onChange }: FieldProps) {
  const error = errors[path]
  const hint = spec.help ?? undefined
  switch (spec.type) {
    case 'boolean':
      return <Checkbox spec={spec} checked={value === true} onChange={onChange} hint={hint} />
    case 'enum':
      return (
        <NativeSelect
          label={labelOf(spec)}
          options={spec.options ?? []}
          emptyLabel={null}
          value={String(value ?? '')}
          error={error}
          onChange={(e) => onChange(e.target.value)}
        />
      )
    case 'list':
      return (
        <ListField
          spec={spec}
          path={path}
          items={Array.isArray(value) ? (value as Inputs[]) : []}
          errors={errors}
          onChange={onChange}
        />
      )
    default:
      return (
        <FormField
          label={labelOf(spec)}
          hint={hint}
          error={error}
          value={String(value ?? '')}
          onChange={(e) => onChange(e.target.value)}
          // Text inputs, not type=number: no scroll-wheel surprises, and "" or "1." survive typing.
          inputMode={
            spec.type === 'integer' ? 'numeric' : spec.type === 'number' ? 'decimal' : 'text'
          }
          autoComplete="off"
        />
      )
  }
}

function Checkbox({
  spec,
  checked,
  hint,
  onChange,
}: {
  spec: FieldSpec
  checked: boolean
  hint?: string
  onChange: (v: boolean) => void
}) {
  const id = useId()
  return (
    <div className="grid gap-1">
      <label className="flex items-center gap-2.5 text-sm font-medium">
        <input
          type="checkbox"
          className="size-4 accent-primary"
          checked={checked}
          aria-describedby={hint ? `${id}-hint` : undefined}
          onChange={(e) => onChange(e.target.checked)}
        />
        {spec.label}
      </label>
      {hint ? (
        <p id={`${id}-hint`} className="pl-6.5 text-sm text-muted-foreground">
          {hint}
        </p>
      ) : null}
    </div>
  )
}

function ListField({
  spec,
  path,
  items,
  errors,
  onChange,
}: {
  spec: FieldSpec
  path: string
  items: Inputs[]
  errors: FieldErrors
  onChange: (items: Inputs[]) => void
}) {
  const itemFields = spec.item_fields ?? []
  const full = spec.max_items != null && items.length >= spec.max_items
  const update = (i: number, name: string, v: unknown) =>
    onChange(items.map((item, j) => (j === i ? { ...item, [name]: v } : item)))

  return (
    <fieldset className="grid gap-3">
      <legend className="mb-1 text-sm font-medium">{spec.label}</legend>
      {errors[path] ? <p className="text-sm text-destructive">{errors[path]}</p> : null}
      {items.map((item, i) => (
        <div
          key={i}
          className="grid items-end gap-3 rounded-lg border bg-card p-3 sm:grid-cols-[repeat(auto-fit,minmax(8rem,1fr))]"
        >
          {itemFields.map((f) => (
            <Field
              key={f.name}
              spec={f}
              path={`${path}.${i}.${f.name}`}
              value={item[f.name]}
              errors={errors}
              onChange={(v) => update(i, f.name, v)}
            />
          ))}
          <Button
            type="button"
            variant="ghost"
            className="justify-self-start text-muted-foreground"
            aria-label={`Remove row ${i + 1}`}
            onClick={() => onChange(items.filter((_, j) => j !== i))}
          >
            <Trash2 aria-hidden />
            Remove
          </Button>
        </div>
      ))}
      <Button
        type="button"
        variant="outline"
        size="sm"
        className="justify-self-start"
        disabled={full}
        onClick={() => onChange([...items, blankItem(itemFields)])}
      >
        <Plus aria-hidden />
        Add a row
      </Button>
    </fieldset>
  )
}
