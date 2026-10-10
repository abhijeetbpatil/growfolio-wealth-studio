import { useId, type ComponentProps } from 'react'
import type { FieldError } from 'react-hook-form'

import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'

type Props = ComponentProps<typeof Input> & {
  label: string
  error?: FieldError | string
  hint?: string
}

/** Label + input + message, wired for screen readers (aria-invalid, aria-describedby). */
export function FormField({ label, error, hint, ...input }: Props) {
  const id = useId()
  const message = typeof error === 'string' ? error : error?.message
  const describedBy = message ? `${id}-error` : hint ? `${id}-hint` : undefined
  return (
    <div className="grid gap-1.5">
      <Label htmlFor={id}>{label}</Label>
      <Input id={id} aria-invalid={!!message} aria-describedby={describedBy} {...input} />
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
