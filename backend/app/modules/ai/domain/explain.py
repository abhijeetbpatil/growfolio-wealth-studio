"""The figures behind a result, worked out in Python so the model only narrates them (capability C1).
A driver is one labelled figure the explanation rests on; the page shows them as they are."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Literal

DriverKind = Literal["inr", "pct", "years", "months", "number", "text", "date"]


@dataclass(frozen=True)
class Driver:
    label: str
    value: Decimal | str
    kind: DriverKind = "inr"


@dataclass(frozen=True)
class Totals:
    assets: Decimal
    liabilities: Decimal

    @property
    def net_worth(self) -> Decimal:
        return self.assets - self.liabilities


def net_worth_change(then: Totals, now: Totals, since: date) -> list[Driver]:
    """Splits the change in net worth into the change in what's owned and in what's owed. The two always
    add up to the total change: change = Δassets - Δliabilities."""
    return [
        Driver("Compared with", since.isoformat(), "date"),
        Driver("Net worth then", then.net_worth),
        Driver("Net worth now", now.net_worth),
        Driver("Change in net worth", now.net_worth - then.net_worth),
        Driver("Change in what you own", now.assets - then.assets),
        Driver("Change in what you owe", now.liabilities - then.liabilities),
    ]
