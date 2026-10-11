import { Link } from '@tanstack/react-router'
import { CircleAlert, Eye, MessageCircleQuestion, X } from 'lucide-react'

import { Button } from '@/components/ui/button'
import { useAskShown } from '@/features/ai/hooks/useAiAccess'
import { useAskAbout } from '@/features/ai/hooks/usePageSubject'
import type { Subject } from '@/features/ai/types'
import { cn } from '@/lib/utils'

import { useDismiss, useMarkRead, useNudges } from '../hooks/useInbox'
import type { Notification, NudgeArea } from '../types'

// Tone is carried by an icon and words, never by colour alone.
const TONE = {
  act: { label: 'Needs action', icon: CircleAlert, className: 'text-loss' },
  watch: { label: 'Worth a look', icon: Eye, className: 'text-foreground' },
} as const

// The server names an area; the client owns where it lives and how the ask bar names it.
const AREA = {
  goals: { to: '/goals', label: 'Open goals', about: 'this goal' },
  tax: { to: '/tax', label: 'Open tax planner', about: 'your income tax' },
  insurance: { to: '/insurance', label: 'Open insurance', about: 'your insurance cover' },
  net_worth: { to: '/net-worth', label: 'Open net worth', about: 'your net worth' },
  portfolio: { to: '/portfolio', label: 'Open portfolio', about: 'your portfolio' },
} as const satisfies Record<NudgeArea, unknown>

/** One nudge: what's wrong in plain words, where to see it, and (when AI can help with a change to
 *  confirm) a question for the ask bar. `onLeave` runs when an action takes the person elsewhere. */
export function NudgeItem({
  nudge: n,
  canAsk,
  showLink = false,
  onLeave,
}: {
  nudge: Notification
  canAsk: boolean
  showLink?: boolean
  onLeave?: () => void
}) {
  const tone = TONE[n.tone]
  const area = AREA[n.area as NudgeArea]
  const read = useMarkRead()
  const dismiss = useDismiss()
  const askAbout = useAskAbout()
  const seen = () => {
    if (!n.read) read.mutate(n.id)
    onLeave?.()
  }

  return (
    <li className="flex gap-3 py-4 first:pt-0 last:pb-0">
      <tone.icon className={cn('mt-0.5 size-5 shrink-0', tone.className)} aria-hidden />
      <div className="grid min-w-0 flex-1 gap-1">
        <p className={cn('flex items-center gap-2 text-sm font-medium', tone.className)}>
          {tone.label}
          {n.read ? null : (
            <span className="flex items-center gap-1 text-xs text-primary">
              <span className="size-1.5 rounded-full bg-primary" aria-hidden />
              New
            </span>
          )}
        </p>
        <p className="font-semibold">{n.title}</p>
        <p className="num text-sm text-muted-foreground">{n.body}</p>
        <div className="mt-1 flex flex-wrap items-center gap-x-4 gap-y-2">
          {showLink ? (
            <Link
              to={area.to}
              onClick={seen}
              className="text-sm font-medium text-primary underline-offset-4 hover:underline"
            >
              {area.label}
            </Link>
          ) : null}
          {n.fix && n.subject && canAsk ? (
            <Button
              variant="outline"
              size="sm"
              onClick={() => {
                seen()
                askAbout({
                  question: n.fix!,
                  page: { subject: n.subject as unknown as Subject, title: area.about },
                })
              }}
            >
              <MessageCircleQuestion aria-hidden />
              Ask how to fix it
            </Button>
          ) : null}
        </div>
      </div>
      <Button
        variant="ghost"
        size="icon"
        className="size-8 shrink-0"
        aria-label={`Dismiss: ${n.title}`}
        disabled={dismiss.isPending}
        onClick={() => dismiss.mutate(n.id)}
      >
        <X aria-hidden />
      </Button>
    </li>
  )
}

/** The nudges for this page, above its content. Nothing at all when there are none. */
export function Nudges({ area }: { area: NudgeArea }) {
  const nudges = useNudges(area)
  const canAsk = useAskShown()
  if (!nudges.length) return null
  return (
    <section
      aria-label="Needs your attention"
      className="rounded-lg border border-l-4 border-l-primary bg-card p-5"
    >
      <ul className="divide-y">
        {nudges.map((n) => (
          <NudgeItem key={n.id} nudge={n} canAsk={canAsk} />
        ))}
      </ul>
    </section>
  )
}
