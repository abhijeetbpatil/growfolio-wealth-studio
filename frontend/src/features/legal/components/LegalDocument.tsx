import type { ReactNode } from 'react'

export const LAST_UPDATED = '10 October 2026'

/** Shared frame for the legal pages. The text is a placeholder until legal review signs it off. */
export function LegalDocument({ title, children }: { title: string; children: ReactNode }) {
  return (
    <article className="grid gap-8">
      <header className="grid gap-3">
        <h1 className="text-4xl font-semibold">{title}</h1>
        <p className="text-sm text-muted-foreground">Last updated {LAST_UPDATED}</p>
        <p role="note" className="rounded-lg border bg-muted px-4 py-3 text-sm">
          Draft wording, pending legal review. It describes how Growfolio works today, but it is not
          yet a binding agreement.
        </p>
      </header>
      <div className="grid max-w-prose gap-8 leading-relaxed [&_h2]:mb-2 [&_h2]:text-xl [&_h2]:font-semibold [&_li]:ml-5 [&_li]:list-disc [&_p+p]:mt-3 [&_ul]:mt-3 [&_ul]:grid [&_ul]:gap-1">
        {children}
      </div>
    </article>
  )
}
