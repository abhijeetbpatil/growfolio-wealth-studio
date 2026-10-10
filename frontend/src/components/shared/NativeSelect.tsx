import { useId, type ComponentProps } from 'react'

import { Label } from '@/components/ui/label'
import { cn } from '@/lib/utils'

type Props = ComponentProps<'select'> & {
  label: string
  options: readonly { value: string; label: string }[]
  error?: string
  /** Label for the blank choice; null when a value is required. */
  emptyLabel?: string | null
}

/** Native <select>: full keyboard, screen-reader and mobile picker support for free. */
export function NativeSelect({
  label,
  options,
  error,
  emptyLabel = 'Not set',
  className,
  ...props
}: Props) {
  const id = useId()
  return (
    <div className="grid gap-1.5">
      <Label htmlFor={id}>{label}</Label>
      <select
        id={id}
        aria-invalid={!!error}
        aria-describedby={error ? `${id}-error` : undefined}
        className={cn(
          'h-9 w-full rounded-md border border-input bg-card px-3 text-sm shadow-xs outline-none focus-visible:border-ring focus-visible:ring-[3px] focus-visible:ring-ring/50 aria-invalid:border-destructive',
          className,
        )}
        {...props}
      >
        {emptyLabel === null ? null : <option value="">{emptyLabel}</option>}
        {options.map((o) => (
          <option key={o.value} value={o.value}>
            {o.label}
          </option>
        ))}
      </select>
      {error ? (
        <p id={`${id}-error`} className="text-sm text-destructive">
          {error}
        </p>
      ) : null}
    </div>
  )
}
