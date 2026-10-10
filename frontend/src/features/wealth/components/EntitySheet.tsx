import type { ReactNode } from 'react'

import { Button } from '@/components/ui/button'
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
} from '@/components/ui/sheet'
import { cn } from '@/lib/utils'

type Props = {
  open: boolean
  onClose: () => void
  title: string
  description?: string
  /** Room for long-form editing, e.g. a blog post. */
  wide?: boolean
  children: ReactNode
}

/** Side panel that holds an add/edit form, so the list it changes stays in view on wide screens. */
export function EntitySheet({ open, onClose, title, description, wide, children }: Props) {
  return (
    <Sheet open={open} onOpenChange={(o) => (o ? null : onClose())}>
      <SheetContent className={cn('w-full overflow-y-auto', wide ? 'sm:max-w-3xl' : 'sm:max-w-md')}>
        <SheetHeader>
          <SheetTitle className="font-display text-xl">{title}</SheetTitle>
          {description ? <SheetDescription>{description}</SheetDescription> : null}
        </SheetHeader>
        <div className="px-4 pb-8">{children}</div>
      </SheetContent>
    </Sheet>
  )
}

export function FormActions({
  pending,
  label,
  onCancel,
}: {
  pending: boolean
  label: string
  onCancel: () => void
}) {
  return (
    <div className="flex gap-3 pt-2">
      <Button type="submit" disabled={pending}>
        {pending ? 'Saving…' : label}
      </Button>
      <Button type="button" variant="ghost" onClick={onCancel}>
        Cancel
      </Button>
    </div>
  )
}
