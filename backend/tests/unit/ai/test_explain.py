from datetime import date
from decimal import Decimal

from app.modules.ai.domain.explain import Totals, net_worth_change


def test_net_worth_change_splits_into_what_you_own_and_owe() -> None:
    then = Totals(assets=Decimal("1000000"), liabilities=Decimal("600000"))
    now = Totals(assets=Decimal("1250000"), liabilities=Decimal("550000"))
    d = {x.label: x.value for x in net_worth_change(then, now, date(2026, 9, 1))}
    assert d["Compared with"] == "2026-09-01"
    assert (d["Net worth then"], d["Net worth now"]) == (Decimal("400000"), Decimal("700000"))
    assert d["Change in net worth"] == Decimal("300000")
    # Owning more adds, owing less adds: the parts always add up to the total change.
    assert d["Change in what you own"] - d["Change in what you owe"] == d["Change in net worth"]
    assert (d["Change in what you own"], d["Change in what you owe"]) == (
        Decimal("250000"),
        Decimal("-50000"),
    )
