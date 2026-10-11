import { Link } from '@tanstack/react-router'

import { Logo } from '@/components/shared/Logo'
import { Button } from '@/components/ui/button'
import { AiShowcase } from '@/features/ai/components/AiShowcase'

import { CompoundingPanel } from '../components/CompoundingPanel'

const TOOLS = [
  { title: 'Net worth', body: 'Everything you own and owe, tracked month by month.' },
  { title: 'Goals and SIPs', body: 'What each goal needs, and whether your SIPs get you there.' },
  { title: 'Tax planner', body: 'Old regime against new, with your deductions, each year.' },
  { title: 'Insurance check', body: 'Whether your cover matches your family and your loans.' },
] as const

/** The signed-out front door. Signed-in visitors go straight to their dashboard. */
export function LandingPage() {
  return (
    <div className="min-h-dvh">
      <header className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-4 py-6 sm:px-10">
        <Link to="/" className="w-fit rounded-sm text-primary">
          <Logo />
        </Link>
        <nav aria-label="Account" className="flex items-center gap-2">
          <Button variant="ghost" asChild>
            <Link to="/login">Sign in</Link>
          </Button>
          {/* The hero has the sign-up button on phones, where both won't fit beside the logo. */}
          <Button asChild className="hidden sm:inline-flex">
            <Link to="/register">Create an account</Link>
          </Button>
        </nav>
      </header>

      <main className="mx-auto grid max-w-6xl gap-20 px-4 pb-20 sm:px-10">
        <section className="grid items-stretch gap-8 pt-6 lg:grid-cols-[1fr_1fr] lg:pt-12">
          <div className="grid content-center gap-6">
            <h1 className="text-4xl leading-tight font-semibold sm:text-5xl">
              Your household’s money, planned in one place.
            </h1>
            <p className="max-w-prose text-lg text-muted-foreground">
              Track what you own, plan for each goal, compare tax regimes and check your cover.
              Built for Indian families, with the sums done by tested calculators.
            </p>
            <div className="flex flex-wrap gap-3">
              <Button size="lg" asChild>
                <Link to="/register">Start your plan, free</Link>
              </Button>
              <Button size="lg" variant="outline" asChild>
                <Link to="/login">Sign in</Link>
              </Button>
            </div>
          </div>
          <div className="rounded-lg bg-panel p-8 text-panel-foreground sm:p-10">
            <CompoundingPanel />
          </div>
        </section>

        <section aria-labelledby="tools-heading" className="grid gap-6">
          <h2 id="tools-heading" className="text-2xl font-semibold">
            What you can plan
          </h2>
          <ul className="grid gap-x-8 gap-y-6 sm:grid-cols-2 lg:grid-cols-4">
            {TOOLS.map((t) => (
              <li key={t.title} className="grid content-start gap-1">
                <h3 className="font-semibold">{t.title}</h3>
                <p className="text-muted-foreground">{t.body}</p>
              </li>
            ))}
          </ul>
        </section>

        <AiShowcase />
      </main>

      <footer className="border-t">
        <div className="mx-auto flex max-w-6xl flex-wrap gap-x-4 gap-y-1 px-4 py-6 text-xs text-muted-foreground sm:px-10">
          <p>Growfolio is a planning tool, not a registered investment adviser.</p>
          <Link to="/privacy" className="underline-offset-4 hover:underline">
            Privacy
          </Link>
          <Link to="/terms" className="underline-offset-4 hover:underline">
            Terms
          </Link>
        </div>
      </footer>
    </div>
  )
}
