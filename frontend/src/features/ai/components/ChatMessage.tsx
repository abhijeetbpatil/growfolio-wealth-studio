import { TriangleAlert } from 'lucide-react'

import type { Message } from '../types'

import { Feedback } from './AiAccess'

/** One turn. Answers show what they looked at and flag any figure the server couldn't trace to the
 *  user's own data, so a model slip is visible rather than trusted. */
export function ChatMessage({
  message,
}: {
  message: Pick<Message, 'role' | 'content'> & Partial<Message>
}) {
  if (message.role === 'user') {
    return (
      <div className="ml-auto max-w-[85%] rounded-lg bg-secondary px-4 py-3 whitespace-pre-line">
        <span className="sr-only">You asked: </span>
        {message.content}
      </div>
    )
  }
  const tools = message.tools ?? []
  const unverified = message.unverified ?? []
  return (
    <div className="grid max-w-prose gap-3">
      <p className="whitespace-pre-line">
        <span className="sr-only">Assistant: </span>
        {message.content}
      </p>
      {unverified.length > 0 ? (
        <p className="flex gap-2 rounded-md border border-loss/40 px-3 py-2 text-sm">
          <TriangleAlert className="mt-0.5 size-4 shrink-0 text-loss" aria-hidden />
          <span>
            Check before relying on {unverified.length === 1 ? 'this figure' : 'these figures'}:{' '}
            <span className="num font-medium">{unverified.join(', ')}</span>. They don’t match
            anything in your data or the calculators.
          </span>
        </p>
      ) : null}
      {tools.length > 0 ? (
        <p className="text-xs text-muted-foreground">Looked at: {tools.join(', ')}</p>
      ) : null}
      {message.usage_id ? <Feedback feature="copilot.chat" usageId={message.usage_id} /> : null}
    </div>
  )
}

export function Thinking() {
  return (
    <p className="text-sm text-muted-foreground motion-safe:animate-pulse" role="status">
      Looking through your figures…
    </p>
  )
}
