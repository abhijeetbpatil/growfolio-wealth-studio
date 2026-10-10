"""Portfolio maths: per-holding returns, portfolio XIRR, allocation and rule-based insights.

Returns are annualised only once money has been invested for a year; annualising a few weeks of
movement produces meaningless numbers (a 1% gain in 3 days "is" 230% a year).
"""

from collections import Counter, defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Literal, Protocol

from app.modules.wealth.domain.enums import AssetType

ZERO = Decimal(0)
HUNDRED = Decimal(100)
CENT = Decimal("0.01")
MIN_DAYS_TO_ANNUALISE = 365

EQUITY = frozenset({AssetType.MUTUAL_FUND, AssetType.STOCK})
LONG_TERM = frozenset({AssetType.PPF_NPS, AssetType.REAL_ESTATE})


class HoldingLike(Protocol):
    asset_type: str
    amount_invested: Decimal
    current_value: Decimal
    purchase_date: date


def _pct(part: Decimal, whole: Decimal) -> Decimal | None:
    return (part / whole * HUNDRED).quantize(CENT) if whole else None


def cagr_pct(invested: Decimal, value: Decimal, days: int) -> Decimal | None:
    if invested <= 0 or days < MIN_DAYS_TO_ANNUALISE:
        return None
    if value <= 0:
        return Decimal(-100)
    growth = float(value / invested) ** (365 / days) - 1
    return Decimal(str(growth * 100)).quantize(CENT)


def xirr_pct(flows: Sequence[tuple[date, Decimal]]) -> Decimal | None:
    """Annual rate r with sum(cf / (1+r)^(days/365)) = 0, found by bisection.

    Built for portfolio flows (outflows before a final inflow), where the root is unique. Returns
    None when there is no sign change or the flows span less than a year.
    """
    if not flows or not any(cf < 0 for _, cf in flows) or not any(cf > 0 for _, cf in flows):
        return None
    start = min(d for d, _ in flows)
    if (max(d for d, _ in flows) - start).days < MIN_DAYS_TO_ANNUALISE:
        return None
    points = [((d - start).days / 365, float(cf)) for d, cf in flows]

    def npv(r: float) -> float:
        return sum(cf / float((1 + r) ** t) for t, cf in points)

    lo, hi = -0.9999, 1.0
    while npv(hi) > 0:  # widen until the rate is bracketed
        hi *= 2
        if hi > 1e6:
            return None
    if npv(lo) < 0:
        return None
    for _ in range(200):
        mid = (lo + hi) / 2
        if npv(mid) > 0:
            lo = mid
        else:
            hi = mid
        if hi - lo < 1e-10:
            break
    return Decimal(str((lo + hi) / 2 * 100)).quantize(CENT)


@dataclass(frozen=True)
class HoldingReturn:
    gain: Decimal
    gain_pct: Decimal | None
    cagr_pct: Decimal | None
    days_held: int


def holding_return(h: HoldingLike, today: date) -> HoldingReturn:
    days = max((today - h.purchase_date).days, 0)
    gain = h.current_value - h.amount_invested
    return HoldingReturn(
        gain=gain,
        gain_pct=_pct(gain, h.amount_invested),
        cagr_pct=cagr_pct(h.amount_invested, h.current_value, days),
        days_held=days,
    )


@dataclass(frozen=True)
class Allocation:
    asset_type: AssetType
    value: Decimal
    pct: Decimal
    count: int


Tone = Literal["good", "info", "warning"]


@dataclass(frozen=True)
class Insight:
    key: str
    tone: Tone
    title: str
    message: str


@dataclass(frozen=True)
class PortfolioSummary:
    invested: Decimal
    current_value: Decimal
    gain: Decimal
    gain_pct: Decimal | None
    xirr_pct: Decimal | None
    equity_pct: Decimal | None
    allocation: list[Allocation]
    insights: list[Insight]


def allocation(holdings: Sequence[HoldingLike]) -> list[Allocation]:
    value: dict[AssetType, Decimal] = defaultdict(lambda: ZERO)
    count: Counter[AssetType] = Counter()
    for h in holdings:
        t = AssetType(h.asset_type)
        value[t] += h.current_value
        count[t] += 1
    total = sum(value.values(), ZERO)
    rows = [Allocation(t, v, _pct(v, total) or ZERO, count[t]) for t, v in value.items()]
    return sorted(rows, key=lambda a: (-a.value, a.asset_type))


def insights(holdings: Sequence[HoldingLike], alloc: Sequence[Allocation]) -> list[Insight]:
    """Plain-language diversification checks. Thresholds follow common Indian advisory rules of thumb."""
    if not holdings:
        return []
    n = len(holdings)
    equity = sum((a.pct for a in alloc if a.asset_type in EQUITY), ZERO)
    types = {a.asset_type for a in alloc}
    out: list[Insight] = []
    if equity > 70:
        out.append(
            Insight(
                "equity_heavy",
                "warning",
                "Equity heavy",
                f"{equity:.0f}% of your portfolio is in stocks and equity funds. A market fall would hit "
                "it hard; debt or gold would cushion it.",
            )
        )
    elif equity < 30 and n > 3:
        out.append(
            Insight(
                "low_equity",
                "info",
                "Little equity",
                f"Only {equity:.0f}% is in equity. Over long horizons, equity has beaten inflation by the "
                "widest margin, so long-term goals may need more of it.",
            )
        )
    if len(types) < 3 and n > 5:
        out.append(
            Insight(
                "concentrated",
                "warning",
                "Concentrated",
                f"{n} holdings sit in just {len(types)} asset "
                f"{'type' if len(types) == 1 else 'types'}. Spreading across more lowers the risk "
                "of one bad market.",
            )
        )
    if not types & LONG_TERM and n > 3:
        out.append(
            Insight(
                "no_long_term",
                "info",
                "No long-term anchor",
                "Nothing here is in PPF, NPS or property. Locked-in, tax-efficient savings help "
                "retirement plans stay on course.",
            )
        )
    if not out:
        out.append(
            Insight("balanced", "good", "Well balanced", "Your mix of assets looks sensibly diversified.")
        )
    return out


def summarise(holdings: Sequence[HoldingLike], today: date) -> PortfolioSummary:
    invested = sum((h.amount_invested for h in holdings), ZERO)
    value = sum((h.current_value for h in holdings), ZERO)
    alloc = allocation(holdings)
    flows = [(h.purchase_date, -h.amount_invested) for h in holdings if h.amount_invested > 0]
    return PortfolioSummary(
        invested=invested,
        current_value=value,
        gain=value - invested,
        gain_pct=_pct(value - invested, invested),
        xirr_pct=xirr_pct([*flows, (today, value)]) if flows else None,
        equity_pct=sum((a.pct for a in alloc if a.asset_type in EQUITY), ZERO) if alloc else None,
        allocation=alloc,
        insights=insights(holdings, alloc),
    )
