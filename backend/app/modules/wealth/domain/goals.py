"""Goal progress: where current savings and contributions land by the target date, and what it takes.

Uses the calculators' conventions (nominal monthly rate, contributions at the start of each month),
so a goal here and the goal SIP calculator give the same answer.
"""

from dataclasses import dataclass
from datetime import date
from decimal import ROUND_CEILING, Decimal
from typing import Literal

from app.modules.calculators.domain.core import fv_annuity_due, monthly, payment_for_fv
from app.modules.wealth.domain.enums import GoalPriority, GoalType

ZERO = Decimal(0)
CENT = Decimal("0.01")

Horizon = Literal["short", "medium", "long"]
Status = Literal["achieved", "on_track", "behind", "overdue"]

# Used when the user leaves the expected return blank: shorter goals belong in safer, lower-return assets.
DEFAULT_RETURN_PCT: dict[Horizon, Decimal] = {"short": Decimal(6), "medium": Decimal(9), "long": Decimal(12)}


def months_between(start: date, end: date) -> int:
    """Whole months from `start` until `end`; 0 if `end` is not later."""
    months = (end.year - start.year) * 12 + end.month - start.month - (end.day < start.day)
    return max(months, 0)


def horizon(months: int) -> Horizon:
    return "short" if months <= 36 else "medium" if months <= 84 else "long"


@dataclass(frozen=True)
class GoalProgress:
    progress_pct: Decimal
    months_left: int
    horizon: Horizon
    assumed_return_pct: Decimal
    projected_value: Decimal
    shortfall: Decimal
    required_monthly: Decimal
    """Monthly contribution that reaches the target on time, on top of current savings."""
    status: Status


def progress(
    target: Decimal,
    current: Decimal,
    monthly_contribution: Decimal,
    target_date: date,
    today: date,
    expected_return_pct: Decimal | None = None,
) -> GoalProgress:
    n = months_between(today, target_date)
    h = horizon(n)
    rate_pct = expected_return_pct if expected_return_pct is not None else DEFAULT_RETURN_PCT[h]
    r = monthly(rate_pct)
    grown_savings = current * (1 + r) ** n
    projected = grown_savings + fv_annuity_due(monthly_contribution, r, n)
    still_needed = max(target - grown_savings, ZERO)
    if current >= target:
        status: Status = "achieved"
    elif n == 0:
        status = "overdue"
    elif projected >= target:
        status = "on_track"
    else:
        status = "behind"
    return GoalProgress(
        progress_pct=min(current / target * 100, Decimal(100)).quantize(CENT),
        months_left=n,
        horizon=h,
        assumed_return_pct=rate_pct,
        projected_value=projected.quantize(CENT),
        shortfall=max(target - projected, ZERO).quantize(CENT),
        # Rounded up: paying exactly this amount must actually reach the target.
        required_monthly=(payment_for_fv(still_needed, r, n) if n else still_needed).quantize(
            CENT, ROUND_CEILING
        ),
        status=status,
    )


@dataclass(frozen=True)
class Template:
    key: str
    goal_type: GoalType
    name: str
    priority: GoalPriority
    years: int
    target_amount: Decimal
    description: str


TEMPLATES: list[Template] = [
    Template(
        "emergency_fund",
        GoalType.EMERGENCY_FUND,
        "Emergency fund",
        GoalPriority.HIGH,
        1,
        Decimal(300000),
        "Six months of expenses kept somewhere safe and easy to reach.",
    ),
    Template(
        "retirement",
        GoalType.RETIREMENT,
        "Retirement corpus",
        GoalPriority.HIGH,
        25,
        Decimal(50000000),
        "Enough to replace your income once you stop working.",
    ),
    Template(
        "child_education",
        GoalType.CHILD_EDUCATION,
        "Child's higher education",
        GoalPriority.HIGH,
        15,
        Decimal(5000000),
        "College fees, which have been rising faster than general inflation.",
    ),
    Template(
        "house",
        GoalType.HOUSE,
        "Home down payment",
        GoalPriority.MEDIUM,
        5,
        Decimal(2000000),
        "Around 20% of the price, plus registration and stamp duty.",
    ),
    Template(
        "car",
        GoalType.CAR,
        "New car",
        GoalPriority.LOW,
        3,
        Decimal(1000000),
        "Buying outright, or a large enough down payment to keep the loan small.",
    ),
    Template(
        "marriage",
        GoalType.MARRIAGE,
        "Wedding",
        GoalPriority.MEDIUM,
        4,
        Decimal(1500000),
        "Ceremony, travel and setting up a home.",
    ),
    Template(
        "travel",
        GoalType.TRAVEL,
        "International trip",
        GoalPriority.LOW,
        2,
        Decimal(400000),
        "Flights, stays and spending money, saved for rather than put on a card.",
    ),
    Template(
        "wealth_building",
        GoalType.WEALTH_BUILDING,
        "First crore",
        GoalPriority.MEDIUM,
        15,
        Decimal(10000000),
        "Long-term wealth with no fixed purpose yet.",
    ),
]
