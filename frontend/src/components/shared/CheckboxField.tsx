import { useId, type ComponentProps } from 'react'

type Props = Omit<ComponentProps<'input'>, 'type'> & { label: string; hint?: string }

/** Native checkbox with its label and an optional hint underneath. */
export function CheckboxField({ label, hint, className, ...input }: Props) {
  const id = useId()
  return (
    <div className={className}>
      <label className="flex items-start gap-2.5 text-sm font-medium">
        <input
          type="checkbox"
          className="mt-0.5 size-4 shrink-0 accent-primary"
          aria-describedby={hint ? `${id}-hint` : undefined}
          {...input}
        />
        {label}
      </label>
      {hint ? (
        <p id={`${id}-hint`} className="mt-1 pl-6.5 text-sm text-muted-foreground">
          {hint}
        </p>
      ) : null}
    </div>
  )
}
