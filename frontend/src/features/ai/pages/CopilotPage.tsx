import { useSuspenseQuery } from '@tanstack/react-query'
import { getRouteApi, Link, useNavigate } from '@tanstack/react-router'
import { History } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'

import { FormError } from '@/components/shared/FormError'
import { Button } from '@/components/ui/button'
import { Sheet, SheetContent, SheetTitle, SheetTrigger } from '@/components/ui/sheet'
import { ApiError } from '@/lib/api/client'

import { AiLocked, AiPrice } from '../components/AiAccess'
import { ChatMessage, Thinking } from '../components/ChatMessage'
import { Composer } from '../components/Composer'
import { ConversationList } from '../components/ConversationList'
import { useAiFeature, useExposed } from '../hooks/useAiAccess'
import { conversationQuery, useAIStatus, useAsk } from '../hooks/useCopilot'
import type { Message } from '../types'

const route = getRouteApi('/_app/copilot')

const STARTERS = [
  'How am I doing overall?',
  'Am I saving enough for my goals?',
  'How big should my emergency fund be?',
  'Which tax regime suits me better?',
]

export function CopilotPage() {
  const { c } = route.useSearch()
  const navigate = useNavigate()
  const status = useAIStatus()
  const ask = useAsk()
  const { feature, balance } = useAiFeature('copilot.chat')
  const locked = feature !== undefined && !feature.allowed
  const [historyOpen, setHistoryOpen] = useState(false)
  useExposed('copilot.chat', status.enabled)

  // A question asked in this conversation that hasn't been answered yet.
  const pending =
    ask.isPending && ask.variables.conversation_id === c ? ask.variables.message : null

  const send = (message: string) =>
    ask.mutateAsync(
      { message, conversation_id: c },
      {
        onSuccess: (out) => {
          if (!c)
            void navigate({ to: '/copilot', search: { c: out.conversation.id }, replace: true })
        },
      },
    )

  const list = (
    <ConversationList
      current={c}
      onNavigate={() => {
        ask.reset()
        setHistoryOpen(false)
      }}
      onDeleted={(id) => {
        if (id === c) void navigate({ to: '/copilot', search: {}, replace: true })
      }}
    />
  )

  return (
    <div className="grid gap-8">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div className="grid max-w-prose gap-2">
          <h1 className="text-3xl font-semibold sm:text-4xl">Ask about your money</h1>
          <p className="text-muted-foreground">
            Answers come from your own figures and the calculators, not guesses.
          </p>
        </div>
        <Sheet open={historyOpen} onOpenChange={setHistoryOpen}>
          <SheetTrigger asChild>
            <Button variant="outline" className="lg:hidden">
              <History aria-hidden />
              Conversations
            </Button>
          </SheetTrigger>
          <SheetContent side="left" className="w-80 px-4 py-5">
            <SheetTitle>Conversations</SheetTitle>
            <div className="mt-4">{list}</div>
          </SheetContent>
        </Sheet>
      </header>

      <div className="grid gap-8 lg:grid-cols-[15rem_minmax(0,1fr)]">
        <aside className="hidden lg:block">{list}</aside>

        <section aria-label="Conversation" className="grid content-start gap-6">
          {!status.enabled ? (
            <div className="grid max-w-prose gap-3 rounded-lg border bg-card p-6">
              <h2 className="font-semibold">The assistant isn’t switched on yet</h2>
              <p className="text-muted-foreground">
                This server doesn’t have an AI model set up. Your overview still shows a health
                check worked out from your figures.
              </p>
              <Button asChild variant="outline" className="w-fit">
                <Link to="/dashboard">Go to overview</Link>
              </Button>
            </div>
          ) : (
            <>
              {c ? (
                <SavedThread
                  id={c}
                  pending={pending}
                  onFollowUp={send}
                  busy={ask.isPending || locked}
                />
              ) : (
                <Thread
                  messages={[]}
                  pending={pending}
                  onFollowUp={send}
                  busy={ask.isPending || locked}
                />
              )}
              <FormError
                message={
                  ask.error === null
                    ? null
                    : ask.error instanceof ApiError
                      ? ask.error.message
                      : 'Couldn’t send that. Check your connection and try again.'
                }
              />
              {locked ? (
                <AiLocked feature={feature} balance={balance} unit="answer" />
              ) : (
                <div className="grid gap-2">
                  <Composer onSend={send} busy={ask.isPending} />
                  {feature ? <AiPrice feature={feature} balance={balance} unit="answer" /> : null}
                  <p className="text-xs text-muted-foreground">{status.disclaimer}</p>
                </div>
              )}
            </>
          )}
        </section>
      </div>
    </div>
  )
}

function SavedThread({ id, ...rest }: { id: string } & Omit<ThreadProps, 'messages'>) {
  const { data } = useSuspenseQuery(conversationQuery(id))
  return <Thread messages={data.messages} {...rest} />
}

interface ThreadProps {
  messages: Message[]
  pending: string | null
  busy: boolean
  onFollowUp: (text: string) => Promise<unknown>
}

function Thread({ messages, pending, busy, onFollowUp }: ThreadProps) {
  const end = useRef<HTMLDivElement>(null)
  useEffect(() => {
    end.current?.scrollIntoView({ block: 'end' })
  }, [messages.length, pending])

  const last = messages.at(-1)
  const suggestions = messages.length === 0 ? STARTERS : (last?.follow_ups ?? [])

  return (
    <div className="grid gap-6">
      {messages.length === 0 && !pending ? (
        <p className="max-w-prose text-muted-foreground">
          Ask anything about your net worth, investments, goals, insurance or tax. Try one of these:
        </p>
      ) : null}
      <div role="log" aria-live="polite" className="grid gap-6">
        {messages.map((m) => (
          <ChatMessage key={m.id} message={m} />
        ))}
        {pending ? (
          <>
            <ChatMessage message={{ role: 'user', content: pending }} />
            <Thinking />
          </>
        ) : null}
      </div>
      {suggestions.length > 0 && !pending ? (
        <ul className="flex flex-wrap gap-2" aria-label="Suggested questions">
          {suggestions.map((s) => (
            <li key={s}>
              <Button
                variant="outline"
                size="sm"
                className="h-auto py-1.5 text-left whitespace-normal"
                disabled={busy}
                onClick={() => void onFollowUp(s).catch(() => undefined)}
              >
                {s}
              </Button>
            </li>
          ))}
        </ul>
      ) : null}
      <div ref={end} />
    </div>
  )
}
