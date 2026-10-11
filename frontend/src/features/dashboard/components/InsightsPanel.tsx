import { Link } from '@tanstack/react-router'
import {
  CircleAlert,
  CircleCheck,
  Eye,
  LoaderCircle,
  Lock,
  RefreshCw,
  Sparkles,
} from 'lucide-react'

import { Button } from '@/components/ui/button'
import { AiPrice } from '@/features/ai/components/AiAccess'
import { useAiFeature, useExposed } from '@/features/ai/hooks/useAiAccess'
import { formatMoney } from '@/lib/format'
import { cn } from '@/lib/utils'

import { useRefreshInsights } from '../hooks/useDashboard'
import type { Insights, Tone } from '../types'

// The server names an area; the client owns where that lives.
const ROUTE = {
  profile: { to: '/profile', label: 'Open profile' },
  net_worth: { to: '/net-worth', label: 'Open net worth' },
  portfolio: { to: '/portfolio', label: 'Open portfolio' },
  goals: { to: '/goals', label: 'Open goals' },
  insurance: { to: '/insurance', label: 'Open insurance' },
  tax: { to: '/tax', label: 'Open tax planner' },
} as const

// Tone is carried by an icon and words, never by colour alone.
const TONE = {
  act: { label: 'Needs action', icon: CircleAlert, className: 'text-loss' },
  watch: { label: 'Keep an eye on', icon: Eye, className: 'text-foreground' },
  good: { label: 'Going well', icon: CircleCheck, className: 'text-gain' },
} satisfies Record<Tone, unknown>

const when = new Intl.DateTimeFormat('en-IN', { day: 'numeric', month: 'short' })

export function InsightsPanel({ insights }: { insights: Insights }) {
  const refresh = useRefreshInsights()
  const busy = insights.refreshing || refresh.isPending
  const ai = insights.source === 'ai'
  const { feature, balance } = useAiFeature('insights.refresh')
  useExposed('insights.refresh', insights.ai_enabled)

  return (
    <section
      aria-labelledby="insights-heading"
      aria-busy={busy}
      className="grid gap-6 rounded-lg border border-l-4 border-l-primary bg-card p-5 sm:p-7"
    >
      <div className="grid max-w-prose gap-2">
        <h2 id="insights-heading" className="font-display text-2xl font-semibold sm:text-3xl">
          {insights.headline}
        </h2>
        <p className="text-muted-foreground">{insights.summary}</p>
      </div>

      <ul className="grid gap-x-8 gap-y-5 md:grid-cols-2">
        {insights.items.map((item) => {
          const tone = TONE[item.tone]
          const route = ROUTE[item.action as keyof typeof ROUTE]
          return (
            <li key={item.title} className="flex gap-3">
              <tone.icon className={cn('mt-0.5 size-5 shrink-0', tone.className)} aria-hidden />
              <div className="grid gap-1">
                <p className={cn('text-sm font-medium', tone.className)}>{tone.label}</p>
                <p className="font-semibold">{item.title}</p>
                <p className="text-sm text-muted-foreground">{item.detail}</p>
                {route ? (
                  <Link
                    to={route.to}
                    className="w-fit text-sm font-medium text-primary underline-offset-4 hover:underline"
                  >
                    {route.label}
                  </Link>
                ) : null}
              </div>
            </li>
          )
        })}
      </ul>

      <footer className="flex flex-wrap items-center justify-between gap-x-6 gap-y-3 border-t pt-4 text-sm text-muted-foreground">
        <p className="flex items-center gap-2" aria-live="polite">
          {busy ? (
            <>
              <LoaderCircle
                className="size-4 animate-spin motion-reduce:animate-none"
                aria-hidden
              />
              Writing a fresh summary from your latest figures…
            </>
          ) : ai ? (
            <>
              <Sparkles className="size-4" aria-hidden />
              Written by AI from your figures on {when.format(new Date(insights.generated_at))}.
              {insights.stale ? ' Your figures have changed since.' : ''}
            </>
          ) : (
            'Based on your figures as they are now.'
          )}
        </p>
        {!insights.ai_enabled ? null : feature && !feature.allowed ? (
          <p className="flex items-center gap-2">
            <Lock className="size-4 shrink-0" aria-hidden />
            {feature.reason === 'top_up' ? (
              <span>
                An AI summary costs <span className="num">{formatMoney(feature.price_inr)}</span>.{' '}
                <Link
                  to="/wallet"
                  className="font-medium text-primary underline-offset-4 hover:underline"
                >
                  Add money to your wallet
                </Link>
              </span>
            ) : (
              feature.message
            )}
          </p>
        ) : (
          <div className="flex flex-wrap items-center gap-3">
            {feature ? <AiPrice feature={feature} balance={balance} unit="summary" /> : null}
            <Button variant="outline" size="sm" onClick={() => refresh.mutate()} disabled={busy}>
              <RefreshCw aria-hidden />
              {ai ? 'Refresh summary' : 'Get an AI summary'}
            </Button>
          </div>
        )}
        <p className="basis-full text-xs">{insights.disclaimer}</p>
      </footer>
    </section>
  )
}
