import { cn } from '@/lib/utils'

/** Wordmark: a sprout drawn as two rising bars. */
export function Logo({ className }: { className?: string }) {
  return (
    <span
      className={cn('inline-flex items-center gap-2 font-display text-lg font-bold', className)}
    >
      <svg viewBox="0 0 20 20" className="size-6" aria-hidden>
        <rect x="3" y="9" width="5" height="9" rx="1.5" className="fill-current opacity-60" />
        <rect x="11" y="3" width="5" height="15" rx="1.5" className="fill-current" />
      </svg>
      Growfolio
    </span>
  )
}
