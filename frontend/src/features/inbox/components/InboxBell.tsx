import { Bell, CalendarDays, X } from 'lucide-react'
import { useState } from 'react'

import { Button } from '@/components/ui/button'
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetTitle,
  SheetTrigger,
} from '@/components/ui/sheet'
import { Feedback } from '@/features/ai/components/AiAccess'
import { useAskShown } from '@/features/ai/hooks/useAiAccess'

import { useDismiss, useInbox, useMarkAllRead, useWeeklyDigest } from '../hooks/useInbox'
import type { Notification } from '../types'

import { NudgeItem } from './Nudges'

const when = new Intl.DateTimeFormat('en-IN', { day: 'numeric', month: 'short' })

/** The header bell: everything that needs a look across the app, the weekly digest, and its opt-in. */
export function InboxBell() {
  const { data } = useInbox()
  const [open, setOpen] = useState(false)
  const canAsk = useAskShown()
  const allRead = useMarkAllRead()
  const digestSetting = useWeeklyDigest()
  const unread = data?.unread ?? 0
  const digests = data?.items.filter((n) => n.area === 'digest') ?? []
  const nudges = data?.items.filter((n) => n.area !== 'digest') ?? []
  const close = () => setOpen(false)

  return (
    <Sheet open={open} onOpenChange={setOpen}>
      <SheetTrigger asChild>
        <Button
          variant="ghost"
          size="icon"
          className="relative"
          aria-label={unread ? `Inbox, ${unread} unread` : 'Inbox'}
        >
          <Bell aria-hidden />
          {unread ? (
            <span
              aria-hidden
              className="num absolute top-0.5 right-0.5 min-w-4 rounded-full bg-primary px-1 text-[0.625rem] leading-4 font-semibold text-primary-foreground"
            >
              {unread > 9 ? '9+' : unread}
            </span>
          ) : null}
        </Button>
      </SheetTrigger>
      <SheetContent className="w-full gap-6 overflow-y-auto px-5 py-6 sm:max-w-md">
        <div className="grid gap-1 pr-8">
          <SheetTitle>Inbox</SheetTitle>
          <SheetDescription>
            What needs a look, worked out from your own figures each time you open this.
          </SheetDescription>
        </div>

        {data ? (
          <>
            {unread ? (
              <Button
                variant="outline"
                size="sm"
                className="w-fit"
                disabled={allRead.isPending}
                onClick={() => allRead.mutate()}
              >
                Mark all as read
              </Button>
            ) : null}

            {digests.length ? (
              <ul aria-label="Weekly digest" className="grid gap-4">
                {digests.map((d) => (
                  <DigestItem key={d.id} digest={d} disclaimer={data.disclaimer} />
                ))}
              </ul>
            ) : null}

            {nudges.length ? (
              <ul aria-label="Needs a look" className="divide-y">
                {nudges.map((n) => (
                  <NudgeItem key={n.id} nudge={n} canAsk={canAsk} showLink onLeave={close} />
                ))}
              </ul>
            ) : (
              <p className="rounded-lg border border-dashed p-5 text-sm text-muted-foreground">
                Nothing needs a look right now. Renewals, tax dates and goals that slip will show up
                here.
              </p>
            )}

            <label className="mt-auto flex items-start gap-3 border-t pt-4">
              <input
                type="checkbox"
                role="switch"
                checked={digestSetting.isPending ? digestSetting.variables : data.weekly_digest}
                disabled={digestSetting.isPending}
                onChange={(e) => digestSetting.mutate(e.target.checked)}
                className="mt-1 size-4 accent-primary"
              />
              <span className="grid gap-0.5">
                <span className="font-medium">Weekly digest</span>
                <span className="text-sm text-muted-foreground">
                  A short summary here every Monday morning of what needs a look. Free.
                </span>
              </span>
            </label>
          </>
        ) : null}
      </SheetContent>
    </Sheet>
  )
}

function DigestItem({ digest: d, disclaimer }: { digest: Notification; disclaimer: string }) {
  const dismiss = useDismiss()
  const ai = d.source === 'ai'
  return (
    <li className="grid gap-2 rounded-lg bg-muted/60 p-4">
      <div className="flex items-start gap-3">
        <CalendarDays className="mt-0.5 size-5 shrink-0" aria-hidden />
        <div className="grid min-w-0 flex-1 gap-1">
          <p className="text-sm text-muted-foreground">
            Weekly digest, {when.format(new Date(d.created_at))}
            {ai ? ', written by AI from your figures' : ''}
          </p>
          <p className="font-semibold">{d.title}</p>
          <p className="num text-sm">{d.body}</p>
        </div>
        <Button
          variant="ghost"
          size="icon"
          className="size-8 shrink-0"
          aria-label={`Dismiss: ${d.title}`}
          disabled={dismiss.isPending}
          onClick={() => dismiss.mutate(d.id)}
        >
          <X aria-hidden />
        </Button>
      </div>
      {ai && d.usage_id ? (
        <>
          <Feedback feature="digest.weekly" usageId={d.usage_id} />
          <p className="text-xs text-muted-foreground">{disclaimer}</p>
        </>
      ) : null}
    </li>
  )
}
