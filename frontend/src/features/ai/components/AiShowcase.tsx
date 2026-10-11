import {
  Calculator,
  FileSearch,
  Lock,
  MessageSquareText,
  ShieldCheck,
  Sparkles,
} from 'lucide-react'

// How an answer is put together, in order. Describes the real pipeline; no sample answers, so
// nothing here can drift from what the assistant actually says.
const STEPS = [
  {
    icon: MessageSquareText,
    title: 'You ask in your own words',
    body: 'Can we retire at 55? Is our emergency fund enough? Which tax regime suits us this year?',
  },
  {
    icon: Calculator,
    title: 'It looks up your figures',
    body: 'Net worth, goals, SIPs, insurance and tax come from the same tested calculators the rest of Growfolio uses. The AI doesn’t do the maths.',
  },
  {
    icon: FileSearch,
    title: 'It writes a plain answer',
    body: 'Each answer names the figures it used. Any number it can’t trace back to your data is flagged, not hidden.',
  },
] as const

const FEATURES = [
  { title: 'Copilot', body: 'Questions about your own plan, answered from your figures.' },
  { title: 'Dashboard summary', body: 'What needs attention this month, in a few lines.' },
] as const

/** For signed-out visitors: what the AI features do and how they're paid for. Shown, not usable. */
export function AiShowcase() {
  return (
    <section aria-labelledby="ai-heading" className="grid gap-10">
      <div className="grid max-w-prose gap-3">
        <h2 id="ai-heading" className="flex items-center gap-3 text-3xl font-semibold sm:text-4xl">
          <Sparkles className="size-7 shrink-0 text-primary" aria-hidden />
          An assistant that reads your plan
        </h2>
        <p className="text-lg text-muted-foreground">
          It answers from what you’ve put into Growfolio, and only that. It never sees anyone else’s
          data, and it’s a planning aid, not investment advice.
        </p>
      </div>

      <ol className="grid gap-6 md:grid-cols-3">
        {STEPS.map((s, i) => (
          <li key={s.title} className="grid content-start gap-3 border-t-2 border-primary pt-4">
            <p className="flex items-center gap-2 text-sm text-muted-foreground">
              <span className="num font-medium text-foreground">Step {i + 1}</span>
              <s.icon className="size-4" aria-hidden />
            </p>
            <h3 className="text-xl font-semibold">{s.title}</h3>
            <p className="text-muted-foreground">{s.body}</p>
          </li>
        ))}
      </ol>

      <div className="grid gap-6 rounded-lg border bg-card p-5 sm:p-7 lg:grid-cols-[1fr_1.2fr]">
        <div className="grid content-start gap-3">
          <h3 className="flex items-center gap-2 text-xl font-semibold">
            <ShieldCheck className="size-5 text-primary" aria-hidden />
            Pay only for answers you get
          </h3>
          <p className="text-muted-foreground">
            Creating an account is free, and so is everything outside AI. To use AI, add money to
            your Growfolio wallet. The price shows before you ask, and nothing is taken if an answer
            doesn’t come back.
          </p>
        </div>
        <ul className="grid gap-3">
          {FEATURES.map((f) => (
            <li key={f.title} className="flex gap-3 rounded-md border border-dashed p-4">
              <Lock className="mt-0.5 size-4 shrink-0 text-muted-foreground" aria-hidden />
              <span>
                <span className="font-medium">{f.title}</span>
                <span className="sr-only"> (sign in to use)</span>
                <span className="block text-sm text-muted-foreground">{f.body}</span>
              </span>
            </li>
          ))}
        </ul>
      </div>
    </section>
  )
}
