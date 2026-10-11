import { CircleAlert, CircleCheck } from 'lucide-react'

import { ApiError } from '@/lib/api/client'

import type { Finding } from '../types'

/** What a person must check before using an AI result: compliance findings, figures the source
 *  doesn't back, claims the model flagged and anything that was left out. */
export function AiReview({
  findings = [],
  unverified = [],
  unverifiedNote,
  claims = [],
  dropped = [],
}: {
  findings?: Finding[]
  unverified?: string[]
  /** Where the figures should have come from, e.g. "in your research notes". */
  unverifiedNote?: string
  claims?: string[]
  dropped?: string[]
}) {
  const items = [
    ...findings.map((f) => ({
      key: f.code + (f.excerpt ?? ''),
      text: f.message,
      excerpt: f.excerpt,
    })),
    ...(unverified.length
      ? [
          {
            key: 'unverified',
            text: `These figures aren’t ${unverifiedNote ?? 'in the source'}. Check or remove them.`,
            excerpt: unverified.join(', '),
          },
        ]
      : []),
    ...claims.map((c) => ({
      key: `claim:${c}`,
      text: 'Check this before publishing.',
      excerpt: c,
    })),
    ...dropped.map((d) => ({
      key: `dropped:${d}`,
      text: 'Left out, not a valid filter.',
      excerpt: d,
    })),
  ]

  if (!items.length)
    return (
      <p className="flex items-center gap-2 text-sm">
        <CircleCheck className="size-4 shrink-0 text-gain" aria-hidden />
        The automatic checks found nothing. Read it through before you use it.
      </p>
    )
  return (
    <section aria-label="Check before you use this" className="grid gap-2 text-sm">
      <p className="font-medium">
        {items.length === 1 ? '1 thing to check' : `${items.length} things to check`}
      </p>
      <ul className="grid gap-2">
        {items.map((i) => (
          <li key={i.key} className="flex gap-2">
            <CircleAlert className="mt-0.5 size-4 shrink-0 text-loss" aria-hidden />
            <span>
              {i.text}
              {i.excerpt ? (
                <span className="num block text-muted-foreground">“{i.excerpt}”</span>
              ) : null}
            </span>
          </li>
        ))}
      </ul>
    </section>
  )
}

/** Why an AI call didn't produce anything. Nothing is charged when this shows. */
export function AiError({ error }: { error: unknown }) {
  if (!error) return null
  return (
    <p role="alert" className="text-sm text-destructive">
      {error instanceof ApiError ? error.message : 'The AI didn’t answer. Try again.'}
    </p>
  )
}
