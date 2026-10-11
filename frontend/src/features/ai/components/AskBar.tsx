import { Link } from '@tanstack/react-router'
import { Sparkles } from 'lucide-react'
import { useContext, useEffect, useState, type ReactNode } from 'react'

import { Button } from '@/components/ui/button'
import { Sheet, SheetContent, SheetDescription, SheetTitle } from '@/components/ui/sheet'

import { useAiFeature, useExposed } from '../hooks/useAiAccess'
import { useAsk } from '../hooks/useCopilot'
import {
  PageSubjectContext,
  SetPageSubjectContext,
  type PageSubject,
} from '../hooks/usePageSubject'
import type { AskOut } from '../types'

import { AiLocked, AiPrice } from './AiAccess'
import { AiError } from './AiReview'
import { ChatMessage, Thinking } from './ChatMessage'
import { Composer } from './Composer'

// Same as the copilot page: when AI isn't on for this person, the bar isn't there.
const HIDDEN = new Set(['ai_off', 'feature_off', 'no_permission'])
const SHORTCUT =
  typeof navigator !== 'undefined' && /Mac|iP/.test(navigator.platform) ? '⌘K' : 'Ctrl K'

/** Holds what the current page shows, for the ask bar. Wraps the signed-in layout. */
export function AskBarProvider({ children }: { children: ReactNode }) {
  const [page, setPage] = useState<PageSubject | null>(null)
  return (
    <SetPageSubjectContext value={setPage}>
      <PageSubjectContext value={page}>{children}</PageSubjectContext>
    </SetPageSubjectContext>
  )
}

/** Ask a question from any page (Ctrl/Cmd+K). When the page has said what it shows, the question
 *  is about that, and the answer can suggest changes to confirm here. */
export function AskBar() {
  const page = useContext(PageSubjectContext)
  const { feature, balance } = useAiFeature('copilot.chat')
  const shown = feature !== undefined && !HIDDEN.has(feature.reason ?? '')
  const [open, setOpen] = useState(false)

  useEffect(() => {
    if (!shown) return
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault()
        setOpen((o) => !o)
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [shown])

  if (!shown) return null
  return (
    <Sheet open={open} onOpenChange={setOpen}>
      <Button
        variant="outline"
        size="sm"
        aria-keyshortcuts="Control+K Meta+K"
        onClick={() => setOpen(true)}
      >
        <Sparkles aria-hidden />
        Ask
        <kbd
          aria-hidden
          className="ml-1 hidden rounded border bg-muted px-1.5 font-sans text-xs text-muted-foreground sm:inline"
        >
          {SHORTCUT}
        </kbd>
      </Button>
      <SheetContent side="top" className="max-h-[85dvh] overflow-y-auto px-4 py-6 sm:px-6">
        <div className="mx-auto grid w-full max-w-3xl gap-4">
          <div className="grid gap-1">
            <SheetTitle>Ask about your money</SheetTitle>
            <SheetDescription>
              {page
                ? `Asking about ${page.title}. The answer uses the figures on this page.`
                : 'Answers come from your own figures and the calculators.'}
            </SheetDescription>
          </div>
          {feature.allowed ? (
            // A fresh thread per page: a question asked on the goals page is about goals.
            <AskThread
              key={page ? JSON.stringify(page.subject) : 'none'}
              page={page}
              price={<AiPrice feature={feature} balance={balance} unit="answer" />}
            />
          ) : (
            <AiLocked feature={feature} balance={balance} unit="answer" />
          )}
        </div>
      </SheetContent>
    </Sheet>
  )
}

function AskThread({ page, price }: { page: PageSubject | null; price: ReactNode }) {
  const ask = useAsk()
  const [turns, setTurns] = useState<AskOut[]>([])
  const conversation = turns.at(-1)?.conversation.id
  useExposed('copilot.chat')

  const send = (message: string) =>
    ask.mutateAsync(
      { message, conversation_id: conversation, context: page?.subject },
      { onSuccess: (out) => setTurns((t) => [...t, out]) },
    )

  return (
    <div className="grid gap-4">
      <div role="log" aria-live="polite" className="grid gap-5">
        {turns.map((t) => (
          <div key={t.answer.id} className="grid gap-5">
            <ChatMessage message={t.question} />
            <ChatMessage message={t.answer} />
          </div>
        ))}
        {ask.isPending ? (
          <>
            <ChatMessage message={{ role: 'user', content: ask.variables.message }} />
            <Thinking />
          </>
        ) : null}
      </div>
      <AiError error={ask.error} />
      <Composer id="ask-bar-input" onSend={send} busy={ask.isPending} />
      <div className="flex flex-wrap items-center justify-between gap-2">
        {price}
        {conversation ? (
          <Link
            to="/copilot"
            search={{ c: conversation }}
            className="text-sm font-medium text-primary underline-offset-4 hover:underline"
          >
            Continue in Ask Growfolio
          </Link>
        ) : null}
      </div>
      {turns[0] ? <p className="text-xs text-muted-foreground">{turns[0].disclaimer}</p> : null}
    </div>
  )
}
