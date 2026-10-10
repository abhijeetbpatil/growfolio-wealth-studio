import { formatLakhCrore } from '@/lib/format'

// Illustration only: ₹10,000/month SIP at 12% p.a. (1%/month, start-of-month), value at each year end.
// Precomputed with the same formula as the backend SIP calculator; the UI never does financial maths.
const YEARLY = [
  128093, 272432, 435076, 618348, 824864, 1057570, 1319790, 1615266, 1948215, 2323391, 2746148,
  3222522, 3759311, 4364180, 5045760, 5813782, 6679208, 7654392, 8753254, 9991479,
]
const INVESTED_PER_YEAR = 120000
const MAX = YEARLY[YEARLY.length - 1]!
const FINAL = formatLakhCrore(MAX)

const BAR_W = 10
const GAP = 4
const H = 160
const W = YEARLY.length * (BAR_W + GAP) - GAP

/** The one expressive moment in the app: what patience does to a monthly SIP. */
export function CompoundingPanel() {
  return (
    <figure className="flex h-full flex-col justify-between gap-10">
      <p className="max-w-[22ch] font-display text-3xl leading-tight font-semibold sm:text-4xl">
        ₹10,000 a month for 20 years, growing at 12%, becomes{' '}
        <span className="num whitespace-nowrap text-panel-highlight">{FINAL}</span>.
      </p>

      <div>
        <svg
          viewBox={`0 0 ${W} ${H}`}
          className="h-40 w-full max-w-md"
          preserveAspectRatio="none"
          role="img"
          aria-label={`Bar chart: value of the SIP at the end of each year, rising from ₹1.3 lakh in year 1 to ${FINAL} in year 20, against ₹24 lakh invested.`}
        >
          {YEARLY.map((v, i) => {
            const x = i * (BAR_W + GAP)
            const total = (v / MAX) * H
            const invested = (((i + 1) * INVESTED_PER_YEAR) / MAX) * H
            const last = i === YEARLY.length - 1
            return (
              <g key={i}>
                <rect
                  x={x}
                  y={H - total}
                  width={BAR_W}
                  height={total}
                  rx={1.5}
                  className={last ? 'fill-panel-highlight' : 'fill-panel-foreground/35'}
                />
                <rect
                  x={x}
                  y={H - invested}
                  width={BAR_W}
                  height={invested}
                  rx={1.5}
                  className="fill-panel-foreground/80"
                />
              </g>
            )
          })}
        </svg>
        <figcaption className="mt-3 flex max-w-md flex-wrap gap-x-5 gap-y-1 text-sm text-panel-foreground/80">
          <span className="flex items-center gap-2">
            <span className="size-2.5 rounded-sm bg-panel-foreground/80" aria-hidden />
            What you put in: ₹24 lakh
          </span>
          <span className="flex items-center gap-2">
            <span className="size-2.5 rounded-sm bg-panel-foreground/35" aria-hidden />
            What compounding adds
          </span>
        </figcaption>
      </div>
    </figure>
  )
}
