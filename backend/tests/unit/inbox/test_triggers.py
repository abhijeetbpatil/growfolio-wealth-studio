from datetime import date
from decimal import Decimal

from app.modules.inbox.domain.triggers import (
    FIX_GOAL,
    CoverFact,
    Facts,
    GoalFact,
    InstalmentFact,
    PolicyFact,
    TaxFact,
    evaluate,
)

TODAY = date(2026, 12, 1)


def _goal(status: str, **kw: object) -> GoalFact:
    base: dict[str, object] = {
        "id": "g1",
        "name": "Retire at 55",
        "status": status,
        "monthly_contribution": Decimal(25000),
        "projected_value": Decimal(30000000),
        "shortfall": Decimal(20000000),
        "required_monthly": Decimal(61234),
        "target_date": date(2041, 6, 1),
    }
    return GoalFact(**{**base, **kw})  # type: ignore[arg-type]


def _tax(**kw: object) -> TaxFact:
    base: dict[str, object] = {
        "code": "2026-27",
        "label": "FY 2026-27",
        "ends": date(2027, 3, 31),
        "advance_paid": Decimal(0),
        "instalments": (),
        "unused_80c": None,
        "saving_80c": None,
    }
    return TaxFact(**{**base, **kw})  # type: ignore[arg-type]


def keys(f: Facts) -> list[str]:
    return [n.key for n in evaluate(f)]


def test_nothing_to_say_about_an_empty_account() -> None:
    assert evaluate(Facts(today=TODAY)) == []


def test_off_track_goal_quotes_the_projection_and_offers_a_fix() -> None:
    (n,) = evaluate(Facts(today=TODAY, goals=(_goal("behind"), _goal("on_track", id="g2"))))
    assert n.key == "goal:g1:behind" and n.area == "goals" and n.tone == "watch"
    assert n.title == "Retire at 55 is off track"
    assert "₹25,000 a month" in n.body and "₹2,00,00,000 short" in n.body and "₹61,234" in n.body
    assert n.subject == {"kind": "goal", "id": "g1"}
    # The question never carries the goal's name: the goal goes as context instead.
    assert n.fix == FIX_GOAL and "Retire" not in n.fix


def test_a_goal_slipping_to_overdue_is_a_new_event() -> None:
    assert keys(Facts(today=TODAY, goals=(_goal("overdue"),))) == ["goal:g1:overdue"]


def test_advance_tax_nudges_only_inside_the_notice_window_and_while_short() -> None:
    due = InstalmentFact(date(2026, 12, 15), Decimal(90000), "next")
    later = InstalmentFact(date(2027, 3, 15), Decimal(120000), "upcoming")
    t = _tax(advance_paid=Decimal(40000), instalments=(due, later))

    (n,) = evaluate(Facts(today=TODAY, tax=t))
    assert n.key == "advance_tax:2026-27:2026-12-15" and n.tone == "act"
    assert n.title == "Advance tax due by 15 Dec 2026"
    assert "₹90,000" in n.body and "₹40,000" in n.body and "₹50,000 is due" in n.body
    assert n.fix is None  # paying tax is money movement: never proposed

    assert evaluate(Facts(today=date(2026, 11, 1), tax=t)) == []  # more than 30 days out
    assert evaluate(Facts(today=TODAY, tax=_tax(advance_paid=Decimal(90000), instalments=(due,)))) == []


def test_80c_nudge_waits_for_the_last_quarter() -> None:
    t = _tax(unused_80c=Decimal(50000), saving_80c=Decimal(15600))
    assert evaluate(Facts(today=TODAY, tax=t)) == []
    (n,) = evaluate(Facts(today=date(2027, 1, 10), tax=t))
    assert n.key == "80c:2026-27" and n.title == "₹50,000 of your 80C limit is unused"
    assert "31 Mar 2027" in n.body and "₹15,600" in n.body and n.fix


def test_unsaved_tax_plan_says_nothing() -> None:
    assert evaluate(Facts(today=date(2027, 1, 10), tax=None)) == []


def test_renewals_and_cover_gaps() -> None:
    f = Facts(
        today=TODAY,
        policies=(
            PolicyFact("p1", "health", "Star", date(2026, 12, 20), "due"),
            PolicyFact("p2", "motor", "Acko", date(2026, 11, 20), "expired"),
            PolicyFact("p3", "life", "LIC", date(2040, 1, 1), "active"),
        ),
        cover=(CoverFact("life", "gap", Decimal(10000000)), CoverFact("health", "none", None)),
    )
    by_key = {n.key: n for n in evaluate(f)}
    assert set(by_key) == {
        "renewal:p1:2026-12-20",
        "renewal:p2:2026-11-20",
        "cover:life:gap",
        "cover:health:none",
    }
    assert by_key["renewal:p1:2026-12-20"].title == "Your Star health policy ends on 20 Dec 2026"
    assert by_key["renewal:p2:2026-11-20"].title == "Your Acko motor policy ended on 20 Nov 2026"
    assert by_key["cover:life:gap"].title == "Your life cover is ₹1,00,00,000 short"
    assert all(n.fix is None for n in by_key.values())  # buying insurance is never proposed


def test_stale_net_worth() -> None:
    fresh = Facts(today=TODAY, net_worth_items=3, last_snapshot=date(2026, 11, 15))
    assert evaluate(fresh) == []
    (n,) = evaluate(Facts(today=TODAY, net_worth_items=3, last_snapshot=date(2026, 9, 1)))
    assert n.key == "net_worth_stale:2026-09-01" and "1 Sep 2026" in n.body
    assert evaluate(Facts(today=TODAY, net_worth_items=0, last_snapshot=None)) == []


def test_portfolio_drift_against_the_stated_risk_appetite() -> None:
    def f(pct: str, risk: str | None = "moderate", holdings: int = 4) -> Facts:
        return Facts(today=TODAY, holdings=holdings, equity_pct=Decimal(pct), risk_appetite=risk)

    (n,) = evaluate(f("82.5"))
    assert n.key == "drift:moderate:high" and n.title == "82.5% of your portfolio is in equity"
    assert "30–70%" in n.body and "riskier" in n.body and n.fix is None
    assert keys(f("20")) == ["drift:moderate:low"]
    assert evaluate(f("60")) == []
    assert evaluate(f("95", risk=None)) == []
    assert evaluate(f("95", holdings=2)) == []


def test_most_urgent_first() -> None:
    f = Facts(today=TODAY, goals=(_goal("behind"),), cover=(CoverFact("health", "none", None),))
    assert keys(f) == ["cover:health:none", "goal:g1:behind"]
