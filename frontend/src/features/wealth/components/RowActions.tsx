import { Pencil, Trash2 } from 'lucide-react'

import { Button } from '@/components/ui/button'

/** Edit and delete buttons for one row; delete asks first. */
export function RowActions({
  name,
  onEdit,
  onDelete,
  deleting,
}: {
  name: string
  onEdit: () => void
  onDelete: () => void
  deleting: boolean
}) {
  return (
    <div className="flex shrink-0 gap-1">
      <Button variant="ghost" size="icon" aria-label={`Edit ${name}`} onClick={onEdit}>
        <Pencil aria-hidden />
      </Button>
      <Button
        variant="ghost"
        size="icon"
        aria-label={`Delete ${name}`}
        disabled={deleting}
        onClick={() => {
          if (window.confirm(`Delete “${name}”? This can’t be undone.`)) onDelete()
        }}
      >
        <Trash2 aria-hidden />
      </Button>
    </div>
  )
}
