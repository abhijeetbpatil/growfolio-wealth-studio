import { SendHorizontal } from 'lucide-react'
import { useState } from 'react'

import { Button } from '@/components/ui/button'

const MAX = 2000

/** Enter sends, Shift+Enter adds a line. The text stays put if sending fails. */
export function Composer({
  onSend,
  busy,
  id = 'copilot-input',
  initial = '',
}: {
  onSend: (text: string) => Promise<unknown>
  busy: boolean
  id?: string
  /** A question to start from, e.g. one an inbox nudge suggests. */
  initial?: string
}) {
  const [text, setText] = useState(initial)
  const trimmed = text.trim()

  async function send() {
    if (!trimmed || busy) return
    try {
      await onSend(trimmed)
      setText('')
    } catch {
      // The page shows the error; keep the draft so it can be sent again.
    }
  }

  return (
    <form
      className="flex items-end gap-2"
      onSubmit={(e) => {
        e.preventDefault()
        void send()
      }}
    >
      <label htmlFor={id} className="sr-only">
        Your question
      </label>
      <textarea
        id={id}
        rows={2}
        maxLength={MAX}
        value={text}
        onChange={(e) => setText(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
            e.preventDefault()
            void send()
          }
        }}
        placeholder="Ask about your money, e.g. am I saving enough for retirement?"
        className="max-h-48 min-h-11 flex-1 resize-y rounded-md border border-input bg-card px-3 py-2 text-base shadow-xs outline-none placeholder:text-muted-foreground focus-visible:border-ring focus-visible:ring-[3px] focus-visible:ring-ring/50 md:text-sm"
      />
      <Button
        type="submit"
        size="icon"
        className="size-11"
        disabled={!trimmed || busy}
        aria-label="Send"
      >
        <SendHorizontal aria-hidden />
      </Button>
    </form>
  )
}
