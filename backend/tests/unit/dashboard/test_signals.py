from dataclasses import replace
from decimal import Decimal

import pytest

from app.modules.dashboard.domain.signals import Facts, inr, signals

HEALTHY = Facts(
    profile_completion_pct=90,
    monthly_income=Decimal(200_000),
    monthly_expenses=Decimal(100_000),
    liquid_savings=Decimal(700_000),
    assets=Decimal(5_000_000),
    liabilities=Decimal(1_000_000),
    holdings=4,
    goals_total=2,
    goals_behind=0,
    goals_overdue=0,
    life_cover="adequate",
    health_cover="adequate",
    renewals_due=0,
    tax_saving=Decimal(0),
)


@pytest.mark.parametrize(
    ("value", "text"),
    [
        (Decimal(0), "₹0"),
        (Decimal(999), "₹999"),
        (Decimal(1000), "₹1,000"),
        (Decimal(100_000), "₹1,00,000"),
        (Decimal("12345678.6"), "₹1,23,45,679"),
        (Decimal(-150_000), "-₹1,50,000"),
    ],
)
def test_inr_uses_indian_grouping(value: Decimal, text: str) -> None:
    assert inr(value) == text


def test_healthy_finances_are_all_good() -> None:
    out = signals(HEALTHY)
    assert {s.tone for s in out} == {"good"}
    assert [s.title for s in out] == [
        "You save 50% of your income",
        "Cash covers 7 months of expenses",
        "All 2 goals are on track",
    ]


def test_missing_data_becomes_nudges_not_guesses() -> None:
    f = replace(
        HEALTHY,
        profile_completion_pct=20,
        monthly_income=None,
        monthly_expenses=None,
        holdings=0,
        goals_total=0,
    )
    keys = [s.key for s in signals(f)]
    assert keys == ["profile_incomplete", "cash_flow_missing", "no_investments", "no_goals"]
    assert "emergency_fund" not in keys  # can't be worked out without expenses


def test_urgent_first_with_thresholds() -> None:
    f = replace(
        HEALTHY,
        monthly_expenses=Decimal(190_000),  # saves 5%
        liquid_savings=Decimal(190_000),  # 1 month
        liabilities=Decimal(3_000_000),  # 60% of assets
        goals_behind=1,
        goals_overdue=1,
        health_cover="none",
        life_cover="gap",
        renewals_due=1,
        tax_saving=Decimal(46_800),
    )
    out = signals(f)
    tones = [s.tone for s in out]
    assert tones == sorted(tones, key=["act", "watch", "good"].index)
    by_key = {s.key: s for s in out}
    assert by_key["savings_rate"].tone == "act"
    assert by_key["emergency_fund"].title == "Cash covers 1 months of expenses"
    assert by_key["debt_ratio"].tone == "act"
    assert by_key["debt_ratio"].title == "Loans are 60% of what you own"
    assert by_key["goals_behind"].title == "2 of 2 goals are off track"
    assert by_key["health_cover_none"].tone == "act"
    assert by_key["life_cover_gap"].tone == "watch"
    assert by_key["renewals_due"].title == "1 policy needs renewing"
    assert by_key["tax_saving"].title == "You could pay ₹46,800 less tax"
    assert by_key["tax_saving"].action == "tax"


def test_boundaries() -> None:
    f = replace(
        HEALTHY,
        monthly_expenses=Decimal(160_000),  # saves exactly 20%
        liquid_savings=Decimal(480_000),  # exactly 3 months
        liabilities=Decimal(1_500_000),  # exactly 30% of assets
        tax_saving=Decimal(999),
    )
    by_key = {s.key: s for s in signals(f)}
    assert by_key["savings_rate"].tone == "good"
    assert by_key["emergency_fund"].tone == "watch"
    assert "debt_ratio" not in by_key
    assert "tax_saving" not in by_key
