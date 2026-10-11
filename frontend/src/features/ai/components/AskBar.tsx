import { Link } from '@tanstack/react-router'
import { Sparkles } from 'lucide-react'
import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from 'react'

import { Button } from '@/components/ui/button'
import { Sheet, SheetContent, SheetDescription, SheetTitle } from '@/components/ui/sheet'

import { isAskShown, useAiFeature, useExposed } from '../hooks/useAiAccess'
import { useAsk } from '../hooks/useCopilot'
import {
  AskAboutContext,
  PageSubjectContext,
  SetPageSubjectContext,
  type AskRequest,
  type PageSubject,
} from '../hooks/usePageSubject'
import type { AskOut } from '../types'

import { AiLocked, AiPrice } from './AiAccess'
import { AiError } from './AiReview'
import { ChatMessage, Thinking } from './ChatMessage'
import { Composer } from './Composer'

const SHORTCUT =
  typeof navigator !== 'undefined' && /Mac|iP/.test(navigator.platform) ? '⌘K' : 'Ctrl K'

interface Bar {
  open: boolean
  /** A question asked from elsewhere (an inbox "fix it"), until the bar closes. */
  request: AskRequest | null
  setOpen: (open: boolean) => void
  toggle: () => void
}
const BarContext = createContext<Bar | null>(null)

/** Holds what the current page shows and whether the ask bar is open. Wraps the signed-in layout. */
export function AskBarProvider({ children }: { children: ReactNode }) {
  const [page, setPage] = useState<PageSubject | null>(null)
  const [open, setOpenState] = useState(false)
  const [request, setRequest] = useState<AskRequest | null>(null)
  const actions = useMemo(
    () => ({
      setOpen: (o: boolean) => {
        setOpenState(o)
        if (!o) setRequest(null)
      },
      toggle: () => {
        setOpenState((o) => !o)
        setRequest(null)
      },
      ask: (r: AskRequest) => {
        setRequest(r)
        setOpenState(true)
      },
    }),
    [],
  )
  const bar = useMemo(() => ({ open, request, ...actions }), [open, request, actions])
  return (
    <SetPageSubjectContext value={setPage}>
      <AskAboutContext value={actions.ask}>
        <BarContext value={bar}>
          <PageSubjectContext value={page}>{children}</PageSubjectContext>
        </BarContext>
      </AskAboutContext>
    </SetPageSubjectContext>
  )
}

/** Ask a question from any page (Ctrl/Cmd+K). When the page has said what it shows, the question
 *  is about that, and the answer can suggest changes to confirm here. */
export function AskBar() {
  const bar = useContext(BarContext)
  if (!bar) throw new Error('AskBar needs an AskBarProvider')
  const { open, request, setOpen, toggle } = bar
  const current = useContext(PageSubjectContext)
  const page = request?.page ?? current
  const { feature, balance } = useAiFeature('copilot.chat')
  const shown = isAskShown(feature)

  useEffect(() => {
    if (!shown) return
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault()
        toggle()
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [shown, toggle])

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
              key={`${page ? JSON.stringify(page.subject) : 'none'}:${request?.question ?? ''}`}
              page={page}
              initial={request?.question}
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

function AskThread({
  page,
  price,
  initial,
}: {
  page: PageSubject | null
  price: ReactNode
  initial?: string
}) {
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
      <Composer id="ask-bar-input" onSend={send} busy={ask.isPending} initial={initial} />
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
