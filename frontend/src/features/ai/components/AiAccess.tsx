import { Link } from '@tanstack/react-router'
import { Lock, ThumbsDown, ThumbsUp } from 'lucide-react'
import { useState, type ReactNode } from 'react'

import { Button } from '@/components/ui/button'
import { formatMoney } from '@/lib/format'

import { recordAiEvent, useAiFeature, useExposed } from '../hooks/useAiAccess'
import type { FeatureAccess } from '../types'

/** Why a feature can't be used right now, and the way to unlock it when there is one. The feature
 *  stays visible: people see what they'd get. */
export function AiLocked({
  feature,
  balance,
  unit,
}: {
  feature: FeatureAccess
  balance?: string
  /** What one use buys, e.g. "answer" or "summary". */
  unit: string
}) {
  const topUp = feature.reason === 'top_up'
  return (
    <div className="grid max-w-prose gap-3 rounded-lg border border-dashed bg-card p-5">
      <p className="flex items-center gap-2 font-semibold">
        <Lock className="size-4" aria-hidden />
        {topUp ? 'Add money to use AI' : `${feature.label} isn’t available right now`}
      </p>
      <p className="text-muted-foreground">
        {topUp ? (
          <>
            Each {unit} costs <span className="num">{formatMoney(feature.price_inr)}</span> from
            your wallet, taken only when you get one. Your balance is{' '}
            <span className="num">{formatMoney(balance ?? 0)}</span>.
          </>
        ) : (
          feature.message
        )}
      </p>
      {topUp ? (
        <Button asChild variant="outline" className="w-fit">
          <Link to="/wallet">Go to wallet</Link>
        </Button>
      ) : null}
    </div>
  )
}

/** Shows `children` when this person may use the feature now, why not when they can't, and nothing
 *  when it isn't theirs to see (e.g. a staff tool without its AI permission). */
export function AiGate({
  feature: key,
  unit,
  children,
}: {
  feature: string
  unit: string
  children: ReactNode
}) {
  const { feature, balance } = useAiFeature(key)
  useExposed(key, feature !== undefined)
  if (!feature) return null
  if (feature.allowed) return children
  if (feature.reason === 'top_up')
    return <AiLocked feature={feature} balance={balance} unit={unit} />
  return (
    <p className="flex items-center gap-2 text-sm text-muted-foreground">
      <Lock className="size-4 shrink-0" aria-hidden />
      {feature.message}
    </p>
  )
}

/** The cost of one use, said once next to the button that spends it. Nothing for unmetered users. */
export function AiPrice({
  feature,
  balance,
  unit,
}: {
  feature: FeatureAccess
  balance?: string
  unit: string
}) {
  if (Number(feature.price_inr) === 0) return null
  return (
    <span className="text-xs text-muted-foreground">
      <span className="num">{formatMoney(feature.price_inr)}</span> per {unit} from your wallet,
      only when you get one
      {balance !== undefined ? (
        <>
          {' '}
          (balance <span className="num">{formatMoney(balance)}</span>)
        </>
      ) : null}
      .
    </span>
  )
}

/** Was this result useful? One tap; the answer goes to the AI operations report. */
export function Feedback({ feature, usageId }: { feature: string; usageId: string }) {
  const [vote, setVote] = useState<'helpful' | 'not_helpful'>()
  const send = (v: 'helpful' | 'not_helpful') => {
    if (vote) return
    setVote(v)
    void recordAiEvent(feature, v, usageId)
  }
  return (
    <div className="flex items-center gap-1 text-xs text-muted-foreground">
      <span className="mr-1">{vote ? 'Thanks for the feedback.' : 'Was this helpful?'}</span>
      <Button
        variant="ghost"
        size="icon"
        className="size-7"
        aria-label="Helpful"
        aria-pressed={vote === 'helpful'}
        disabled={!!vote && vote !== 'helpful'}
        onClick={() => send('helpful')}
      >
        <ThumbsUp aria-hidden className={vote === 'helpful' ? 'fill-current' : undefined} />
      </Button>
      <Button
        variant="ghost"
        size="icon"
        className="size-7"
        aria-label="Not helpful"
        aria-pressed={vote === 'not_helpful'}
        disabled={!!vote && vote !== 'not_helpful'}
        onClick={() => send('not_helpful')}
      >
        <ThumbsDown aria-hidden className={vote === 'not_helpful' ? 'fill-current' : undefined} />
      </Button>
    </div>
  )
}
