from dataclasses import dataclass
from datetime import date
from decimal import Decimal as D

import pytest

from app.modules.wealth.domain import goals, insurance, networth, portfolio
from app.modules.wealth.domain.enums import AssetType, NetWorthCategory, PolicyType

TODAY = date(2026, 1, 15)


# ---- Net worth -------------------------------------------------------------------------------


def test_net_worth_totals_and_debt_ratio() -> None:
    nw = networth.summarise(
        [
            (NetWorthCategory.CASH, D(200000)),
            (NetWorthCategory.REAL_ESTATE, D(5000000)),
            (NetWorthCategory.CASH, D(50000)),
            (NetWorthCategory.HOME_LOAN, D(3000000)),
            (NetWorthCategory.CREDIT_CARD, D(25000)),
        ]
    )
    assert (nw.assets, nw.liabilities, nw.net_worth) == (D(5250000), D(3025000), D(2225000))
    assert nw.debt_ratio_pct == D("57.62")
    assert nw.by_category[NetWorthCategory.CASH] == D(250000)
    assert next(iter(nw.by_category)) is NetWorthCategory.REAL_ESTATE  # largest first


def test_net_worth_with_only_debts() -> None:
    nw = networth.summarise([(NetWorthCategory.PERSONAL_LOAN, D(100000))])
    assert nw.net_worth == D(-100000)
    assert nw.debt_ratio_pct is None


# ---- Portfolio -------------------------------------------------------------------------------


@dataclass
class H:
    asset_type: str
    amount_invested: D
    current_value: D
    purchase_date: date


def test_xirr_matches_the_spreadsheet_reference() -> None:
    # The worked example from the XIRR spreadsheet function documentation: 37.34%.
    flows = [
        (date(2008, 1, 1), D(-10000)),
        (date(2008, 3, 1), D(2750)),
        (date(2008, 10, 30), D(4250)),
        (date(2009, 2, 15), D(3250)),
        (date(2009, 4, 1), D(2750)),
    ]
    assert portfolio.xirr_pct(flows) == D("37.34")


def test_xirr_needs_a_year_and_both_directions() -> None:
    assert portfolio.xirr_pct([(date(2025, 6, 1), D(-100)), (TODAY, D(120))]) is None
    assert portfolio.xirr_pct([(date(2020, 1, 1), D(-100))]) is None
    assert portfolio.xirr_pct([(date(2020, 1, 1), D(-100)), (TODAY, D(0))]) is None


def test_xirr_of_a_loss() -> None:
    rate = portfolio.xirr_pct([(date(2024, 1, 15), D(-100000)), (date(2026, 1, 14), D(81000))])
    assert rate == D("-10.00")


def test_holding_return_annualises_only_after_a_year() -> None:
    old = portfolio.holding_return(H("stock", D(100000), D(121000), date(2024, 1, 16)), TODAY)
    assert old.gain == D(21000)
    assert old.gain_pct == D("21.00")
    assert old.cagr_pct == D("10.00")
    young = portfolio.holding_return(H("stock", D(100000), D(110000), date(2025, 12, 1)), TODAY)
    assert young.cagr_pct is None
    assert young.days_held == 45
    gift = portfolio.holding_return(H("gold", D(0), D(5000), date(2020, 1, 1)), TODAY)
    assert (gift.gain_pct, gift.cagr_pct) == (None, None)


def test_portfolio_summary_allocation_and_xirr() -> None:
    holdings = [
        H("mutual_fund", D(100000), D(150000), date(2022, 1, 15)),
        H("fixed_deposit", D(100000), D(120000), date(2023, 1, 15)),
        H("gold", D(50000), D(80000), date(2024, 1, 15)),
    ]
    s = portfolio.summarise(holdings, TODAY)
    assert (s.invested, s.current_value, s.gain, s.gain_pct) == (D(250000), D(350000), D(100000), D("40.00"))
    assert [(a.asset_type, a.pct) for a in s.allocation] == [
        (AssetType.MUTUAL_FUND, D("42.86")),
        (AssetType.FIXED_DEPOSIT, D("34.29")),
        (AssetType.GOLD, D("22.86")),
    ]
    assert s.equity_pct == D("42.86")
    assert s.xirr_pct is not None and D(10) < s.xirr_pct < D(14)
    assert [i.key for i in s.insights] == ["balanced"]


def test_empty_portfolio() -> None:
    s = portfolio.summarise([], TODAY)
    assert (s.invested, s.xirr_pct, s.equity_pct, s.allocation, s.insights) == (D(0), None, None, [], [])


def _many(asset_type: str, n: int) -> list[H]:
    return [H(asset_type, D(1000), D(1000), date(2025, 1, 1)) for _ in range(n)]


@pytest.mark.parametrize(
    ("holdings", "keys"),
    [
        (_many("stock", 1), ["equity_heavy"]),
        (_many("stock", 6), ["equity_heavy", "concentrated", "no_long_term"]),
        (_many("fixed_deposit", 3) + _many("gold", 1), ["low_equity", "no_long_term"]),
        (_many("fixed_deposit", 2) + _many("ppf_nps", 2), ["low_equity"]),
        (_many("stock", 2) + _many("ppf_nps", 2) + _many("gold", 1), ["balanced"]),
    ],
)
def test_insights(holdings: list[H], keys: list[str]) -> None:
    alloc = portfolio.allocation(holdings)
    assert [i.key for i in portfolio.insights(holdings, alloc)] == keys


# ---- Goals -----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("start", "end", "months"),
    [
        (date(2026, 1, 15), date(2046, 1, 15), 240),
        (date(2026, 1, 31), date(2026, 2, 28), 0),
        (date(2026, 1, 15), date(2026, 2, 15), 1),
        (date(2026, 1, 15), date(2025, 1, 15), 0),
    ],
)
def test_months_between(start: date, end: date, months: int) -> None:
    assert goals.months_between(start, end) == months


def test_goal_progress_agrees_with_the_sip_calculator() -> None:
    # The SIP calculator: 10,000 a month for 20 years at 12% grows to 99,91,479.19.
    p = goals.progress(D("9991479.19"), D(0), D(10000), date(2046, 1, 15), TODAY, D(12))
    assert p.projected_value == D("9991479.19")
    assert p.required_monthly == D("10000.00")
    assert p.status == "on_track"
    assert p.horizon == "long"
    assert p.shortfall == D(0)


def test_goal_progress_behind_uses_horizon_default_return() -> None:
    p = goals.progress(D(600000), D(100000), D(5000), date(2028, 1, 15), TODAY)
    assert p.horizon == "short"
    assert p.assumed_return_pct == D(6)
    assert p.months_left == 24
    assert p.progress_pct == D("16.67")
    assert p.status == "behind"
    assert p.shortfall > 0
    # Contributing the required amount instead would close the gap exactly.
    fixed = goals.progress(D(600000), D(100000), p.required_monthly, date(2028, 1, 15), TODAY)
    assert fixed.status == "on_track"
    assert fixed.shortfall < D(1)


def test_goal_progress_achieved_and_overdue() -> None:
    done = goals.progress(D(100000), D(120000), D(0), date(2027, 1, 1), TODAY)
    assert (done.status, done.progress_pct, done.required_monthly) == ("achieved", D(100), D(0))
    late = goals.progress(D(100000), D(40000), D(0), date(2026, 1, 1), TODAY)
    assert (late.status, late.months_left, late.required_monthly) == ("overdue", 0, D(60000))


# ---- Insurance -------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("city", "tier"),
    [(" Mumbai ", "metro"), ("bangalore", "metro"), ("Jaipur", "tier1"), ("Satara", "tier2"), (None, None)],
)
def test_city_tier(city: str | None, tier: str | None) -> None:
    assert insurance.city_tier(city) == tier


def test_recommendations() -> None:
    assert insurance.recommend(PolicyType.LIFE, D(100000), 2, "Pune").amount == D(18000000)
    assert insurance.recommend(PolicyType.ACCIDENT, D(100000), 2, "Pune").amount == D(12000000)
    health = insurance.recommend(PolicyType.HEALTH, None, 3, "Pune")
    assert health.amount == D(4000000)
    assert health.basis == "10 lakh for each of 4 people in a metro."
    assert insurance.recommend(PolicyType.HEALTH, None, None, None).amount == D(500000)
    assert insurance.recommend(PolicyType.LIFE, None, 0, None).amount is None
    assert insurance.recommend(PolicyType.VEHICLE, D(100000), 0, None).amount is None


@pytest.mark.parametrize(
    ("start", "end", "status"),
    [
        (date(2025, 6, 1), date(2026, 6, 1), "active"),
        (date(2025, 2, 1), date(2026, 2, 1), "due"),
        (date(2025, 2, 1), date(2026, 3, 1), "due"),  # exactly 45 days out
        (date(2024, 1, 1), date(2026, 1, 14), "expired"),
        (date(2026, 2, 1), date(2027, 2, 1), "upcoming"),
        (date(2020, 1, 1), None, "active"),
    ],
)
def test_renewal_status(start: date, end: date | None, status: str) -> None:
    assert insurance.renewal_status(start, end, TODAY) == status


@dataclass
class P:
    policy_type: str
    sum_insured: D
    start_date: date
    end_date: date | None


def test_cover_counts_only_policies_in_force() -> None:
    policies = [
        P("life", D(10000000), date(2020, 1, 1), date(2050, 1, 1)),
        P("life", D(5000000), date(2015, 1, 1), date(2025, 1, 1)),  # expired
        P("health", D(1000000), date(2025, 6, 1), date(2026, 6, 1)),
        P("health", D(1000000), date(2025, 6, 1), date(2026, 6, 1)),
    ]
    by_type = {c.policy_type: c for c in insurance.cover(policies, TODAY, D(50000), 1, "Chennai")}
    life = by_type[PolicyType.LIFE]
    assert (life.existing, life.recommended, life.gap, life.status) == (
        D(10000000),
        D(9000000),
        D(0),
        "adequate",
    )
    health = by_type[PolicyType.HEALTH]
    assert (health.existing, health.recommended, health.gap) == (D(2000000), D(2000000), D(0))
    accident = by_type[PolicyType.ACCIDENT]
    assert (accident.status, accident.gap, accident.coverage_pct) == ("none", D(6000000), D(0))
    assert by_type[PolicyType.VEHICLE].status == "no_target"
