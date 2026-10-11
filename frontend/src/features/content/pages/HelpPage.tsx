import { keepPreviousData, useQuery, useSuspenseQuery } from '@tanstack/react-query'
import { Link } from '@tanstack/react-router'
import { ChevronDown, FileText, Search } from 'lucide-react'
import { useDeferredValue, useState } from 'react'

import { Input } from '@/components/ui/input'

import { HelpAsk } from '../components/HelpAsk'
import { helpQuery, helpSearchQuery } from '../hooks/useContent'
import type { FaqPublic } from '../types'

const OTHER = 'Other questions'

/** FAQs arrive sorted (category, then position), so grouping keeps that order. */
function group(faqs: FaqPublic[]) {
  const groups = new Map<string, FaqPublic[]>()
  for (const f of faqs) {
    const key = f.category ?? OTHER
    groups.set(key, [...(groups.get(key) ?? []), f])
  }
  return [...groups]
}

export function HelpPage() {
  const faqs = useSuspenseQuery(helpQuery).data
  const [q, setQ] = useState('')
  const term = useDeferredValue(q.trim().toLowerCase())
  const shown = term
    ? faqs.filter((f) => `${f.question} ${f.answer}`.toLowerCase().includes(term))
    : faqs
  // Articles come from the server's search, which matches any of the words, not the exact phrase.
  const hits = useQuery({ ...helpSearchQuery(term), placeholderData: keepPreviousData }).data
  const articles = term ? (hits ?? []).filter((h) => h.kind === 'post') : []

  return (
    <div className="grid max-w-3xl gap-8">
      <header>
        <h1 className="text-3xl font-semibold">Help</h1>
        <p className="mt-1 text-muted-foreground">
          Answers to common questions. For anything else, ask your Growfolio admin.
        </p>
      </header>

      <HelpAsk />

      {faqs.length === 0 ? (
        <p className="text-muted-foreground">No help articles yet.</p>
      ) : (
        <>
          <div className="relative sm:w-80">
            <Search className="absolute top-2.5 left-3 size-4 text-muted-foreground" aria-hidden />
            <Input
              type="search"
              aria-label="Search help"
              placeholder="Search help"
              className="pl-9"
              value={q}
              onChange={(e) => setQ(e.target.value)}
            />
          </div>
          {articles.length ? (
            <section aria-labelledby="help-articles" className="grid gap-2">
              <h2 id="help-articles" className="text-xl font-semibold">
                Articles
              </h2>
              <ul className="divide-y rounded-lg border bg-card">
                {articles.map((a) => (
                  <li key={a.id} className="flex gap-3 px-4 py-3">
                    <FileText className="mt-1 size-4 shrink-0 text-muted-foreground" aria-hidden />
                    <span className="grid gap-0.5">
                      <Link
                        to="/blog/$slug"
                        params={{ slug: a.slug ?? '' }}
                        className="font-medium text-primary underline-offset-4 hover:underline"
                      >
                        {a.title}
                      </Link>
                      <span className="text-sm text-muted-foreground">{a.snippet}</span>
                    </span>
                  </li>
                ))}
              </ul>
            </section>
          ) : null}
          {shown.length === 0 && articles.length === 0 ? (
            <p className="text-muted-foreground">
              Nothing matches “{q.trim()}”. Try a shorter word, or{' '}
              <Link
                to="/copilot"
                className="font-medium text-primary underline-offset-4 hover:underline"
              >
                ask Growfolio
              </Link>
              .
            </p>
          ) : (
            group(shown).map(([category, items], i) => (
              <section key={category} aria-labelledby={`faq-${i}`} className="grid gap-2">
                <h2 id={`faq-${i}`} className="text-xl font-semibold">
                  {category}
                </h2>
                <div className="divide-y rounded-lg border bg-card">
                  {items.map((f) => (
                    // Native disclosure: keyboard and screen readers work without any JS.
                    <details key={f.id} className="group px-4" open={!!term}>
                      <summary className="flex cursor-pointer list-none items-center justify-between gap-4 py-4 font-medium [&::-webkit-details-marker]:hidden">
                        {f.question}
                        <ChevronDown
                          className="size-4 shrink-0 text-muted-foreground transition-transform group-open:rotate-180 motion-reduce:transition-none"
                          aria-hidden
                        />
                      </summary>
                      <p className="pb-4 whitespace-pre-line text-muted-foreground">{f.answer}</p>
                    </details>
                  ))}
                </div>
              </section>
            ))
          )}
        </>
      )}
      <p className="text-sm text-muted-foreground">
        How we handle your data is in the{' '}
        <Link to="/privacy" className="font-medium text-primary underline-offset-4 hover:underline">
          privacy notice
        </Link>
        . The rules for using Growfolio are in the{' '}
        <Link to="/terms" className="font-medium text-primary underline-offset-4 hover:underline">
          terms of use
        </Link>
        .
      </p>
    </div>
  )
}
