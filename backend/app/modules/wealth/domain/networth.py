"""Net worth totals. Pure: callers pass (category, amount) pairs, including the tracked portfolio."""

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from decimal import Decimal

from app.modules.wealth.domain.enums import ItemKind, NetWorthCategory, kind_of

ZERO = Decimal(0)


@dataclass(frozen=True)
class NetWorth:
    assets: Decimal
    liabilities: Decimal
    net_worth: Decimal
    debt_ratio_pct: Decimal | None
    """Liabilities as a share of assets; None when there are no assets."""
    by_category: dict[NetWorthCategory, Decimal]


def summarise(lines: Iterable[tuple[NetWorthCategory, Decimal]]) -> NetWorth:
    by_category: dict[NetWorthCategory, Decimal] = defaultdict(lambda: ZERO)
    for category, amount in lines:
        by_category[category] += amount
    assets = sum((v for c, v in by_category.items() if kind_of(c) is ItemKind.ASSET), ZERO)
    liabilities = sum((v for c, v in by_category.items() if kind_of(c) is ItemKind.LIABILITY), ZERO)
    return NetWorth(
        assets=assets,
        liabilities=liabilities,
        net_worth=assets - liabilities,
        debt_ratio_pct=(liabilities / assets * 100).quantize(Decimal("0.01")) if assets else None,
        by_category=dict(sorted(by_category.items(), key=lambda kv: kv[1], reverse=True)),
    )
