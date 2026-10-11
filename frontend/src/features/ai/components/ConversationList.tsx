import { Link } from '@tanstack/react-router'
import { Plus, Trash2 } from 'lucide-react'

import { Button } from '@/components/ui/button'
import { cn } from '@/lib/utils'

import { useConversations, useDeleteConversation } from '../hooks/useCopilot'

/** Past conversations, newest first; `current` is highlighted. */
export function ConversationList({
  current,
  onNavigate,
  onDeleted,
}: {
  current?: string
  onNavigate?: () => void
  onDeleted: (id: string) => void
}) {
  const conversations = useConversations()
  const remove = useDeleteConversation()

  return (
    <nav aria-label="Conversations" className="grid content-start gap-3">
      <Button asChild variant="outline" className="justify-start">
        <Link to="/copilot" search={{}} onClick={onNavigate}>
          <Plus aria-hidden />
          New conversation
        </Link>
      </Button>
      {conversations.length === 0 ? (
        <p className="px-1 text-sm text-muted-foreground">Your conversations will show up here.</p>
      ) : (
        <ul className="grid gap-0.5">
          {conversations.map((c) => (
            <li key={c.id} className="group flex items-center gap-1">
              <Link
                to="/copilot"
                search={{ c: c.id }}
                onClick={onNavigate}
                aria-current={c.id === current ? 'page' : undefined}
                className={cn(
                  'min-w-0 flex-1 truncate rounded-md px-3 py-2 text-sm hover:bg-accent',
                  c.id === current && 'bg-accent font-medium',
                )}
              >
                {c.title}
              </Link>
              <Button
                variant="ghost"
                size="icon"
                className="size-8 shrink-0"
                aria-label={`Delete conversation “${c.title}”`}
                disabled={remove.isPending}
                onClick={() => {
                  if (window.confirm(`Delete “${c.title}”? This can’t be undone.`))
                    remove.mutate(c.id, { onSuccess: () => onDeleted(c.id) })
                }}
              >
                <Trash2 aria-hidden />
              </Button>
            </li>
          ))}
        </ul>
      )}
    </nav>
  )
}
