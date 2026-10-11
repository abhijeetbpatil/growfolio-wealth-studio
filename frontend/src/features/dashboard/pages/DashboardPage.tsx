import { Link } from '@tanstack/react-router'

import { ExplainPanel } from '@/features/ai/components/ExplainPanel'
import { usePageSubject } from '@/features/ai/hooks/usePageSubject'

import { InsightsPanel } from '../components/InsightsPanel'
import { OverviewTiles } from '../components/OverviewTiles'
import { useDashboard, useInsights } from '../hooks/useDashboard'

function greeting() {
  const h = new Date().getHours()
  return h < 12 ? 'Good morning' : h < 17 ? 'Good afternoon' : 'Good evening'
}

export function DashboardPage() {
  const data = useDashboard()
  const insights = useInsights()
  usePageSubject({ kind: 'net_worth' }, 'your net worth')

  return (
    <div className="grid gap-10">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <h1 className="text-3xl font-semibold sm:text-4xl">
          {greeting()}, {data.first_name}
        </h1>
        {data.profile_completion_pct < 100 ? (
          <p className="text-sm text-muted-foreground">
            Profile {data.profile_completion_pct}% complete.{' '}
            <Link
              to="/profile"
              className="font-medium text-primary underline-offset-4 hover:underline"
            >
              Finish it
            </Link>{' '}
            for sharper estimates.
          </p>
        ) : null}
      </header>

      <ExplainPanel subject={{ kind: 'net_worth' }} what="my net worth" />

      <InsightsPanel insights={insights} />

      <section aria-labelledby="overview-heading" className="grid gap-4">
        <h2 id="overview-heading" className="text-lg font-semibold">
          Where things stand
        </h2>
        <OverviewTiles data={data} />
      </section>
    </div>
  )
}
