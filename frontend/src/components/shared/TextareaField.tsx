import { useId, type ComponentProps } from 'react'
import type { FieldError } from 'react-hook-form'

import { Label } from '@/components/ui/label'

type Props = ComponentProps<'textarea'> & {
  label: string
  error?: FieldError | string
  hint?: string
}

/** FormField's multi-line twin. */
export function TextareaField({ label, error, hint, rows = 4, ...input }: Props) {
  const id = useId()
  const message = typeof error === 'string' ? error : error?.message
  const describedBy = message ? `${id}-error` : hint ? `${id}-hint` : undefined
  return (
    <div className="grid gap-1.5">
      <Label htmlFor={id}>{label}</Label>
      <textarea
        id={id}
        rows={rows}
        aria-invalid={!!message}
        aria-describedby={describedBy}
        className="w-full rounded-md border border-input bg-card px-3 py-2 text-sm shadow-xs outline-none focus-visible:border-ring focus-visible:ring-[3px] focus-visible:ring-ring/50 aria-invalid:border-destructive"
        {...input}
      />
      {message ? (
        <p id={`${id}-error`} className="text-sm text-destructive">
          {message}
        </p>
      ) : hint ? (
        <p id={`${id}-hint`} className="text-sm text-muted-foreground">
          {hint}
        </p>
      ) : null}
    </div>
  )
}
