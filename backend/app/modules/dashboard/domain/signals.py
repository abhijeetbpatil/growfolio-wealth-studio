"""Rule-based health signals over a user's figures. Deterministic, so they double as the Insights fallback
when the AI is off, and as the facts the AI is allowed to talk about."""

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Literal

Tone = Literal["act", "watch", "good"]
Area = Literal["profile", "cash_flow", "emergency_fund", "debt", "investments", "goals", "insurance", "tax"]

# Where each area is fixed in the app; the client maps these to routes.
ACTION: dict[Area, str] = {
    "profile": "profile",
    "cash_flow": "profile",
    "emergency_fund": "net_worth",
    "debt": "net_worth",
    "investments": "portfolio",
    "goals": "goals",
    "insurance": "insurance",
    "tax": "tax",
}

# Thresholds the rules use. Exposed so AI text quoting them counts as grounded.
SAVINGS_GOOD_PCT = Decimal(20)
SAVINGS_LOW_PCT = Decimal(10)
FUND_GOOD_MONTHS = Decimal(6)
FUND_LOW_MONTHS = Decimal(3)
DEBT_WATCH_PCT = Decimal(30)
DEBT_ACT_PCT = Decimal(50)
PROFILE_MIN_PCT = 60
TAX_SAVING_MIN = Decimal(1000)
THRESHOLDS = (
    SAVINGS_GOOD_PCT,
    SAVINGS_LOW_PCT,
    FUND_GOOD_MONTHS,
    FUND_LOW_MONTHS,
    DEBT_WATCH_PCT,
    DEBT_ACT_PCT,
    Decimal(PROFILE_MIN_PCT),
)


@dataclass(frozen=True, slots=True)
class Facts:
    profile_completion_pct: int
    monthly_income: Decimal | None
    monthly_expenses: Decimal | None
    liquid_savings: Decimal
    assets: Decimal
    liabilities: Decimal
    holdings: int
    goals_total: int
    goals_behind: int
    goals_overdue: int
    life_cover: str
    """Cover status for life and health: adequate, gap, none or no_target."""
    health_cover: str
    renewals_due: int
    tax_saving: Decimal
    """Largest single saving the tax planner found for the current year."""


@dataclass(frozen=True, slots=True)
class Signal:
    key: str
    area: Area
    tone: Tone
    title: str
    message: str

    @property
    def action(self) -> str:
        return ACTION[self.area]


def inr(v: Decimal) -> str:
    """₹ with Indian digit grouping, whole rupees: 1234567 -> ₹12,34,567."""
    n = int(v.quantize(Decimal(1), ROUND_HALF_UP))
    sign, s = ("-" if n < 0 else ""), str(abs(n))
    head, tail = s[:-3], s[-3:]
    groups = [head[max(i - 2, 0) : i] for i in range(len(head), 0, -2)][::-1]
    return f"{sign}₹{','.join([*groups, tail]) if head else tail}"


def _one_dp(v: Decimal) -> Decimal:
    return v.quantize(Decimal("0.1"), ROUND_HALF_UP).normalize() + 0


def savings_rate_pct(f: Facts) -> Decimal | None:
    if not f.monthly_income or f.monthly_expenses is None:
        return None
    return _one_dp((f.monthly_income - f.monthly_expenses) / f.monthly_income * 100)


def fund_months(f: Facts) -> Decimal | None:
    if not f.monthly_expenses:
        return None
    return _one_dp(f.liquid_savings / f.monthly_expenses)


def debt_ratio_pct(f: Facts) -> Decimal | None:
    if not f.assets:
        return None
    return _one_dp(f.liabilities / f.assets * 100)


def signals(f: Facts) -> list[Signal]:
    """Most urgent first. Each rule speaks only to figures it has; missing data becomes a nudge."""
    out: list[Signal] = []

    if f.profile_completion_pct < PROFILE_MIN_PCT:
        out.append(
            Signal(
                "profile_incomplete",
                "profile",
                "watch",
                "Finish your profile",
                f"Your profile is {f.profile_completion_pct}% complete. Income, expenses and age make "
                "every other figure here more accurate.",
            )
        )

    rate = savings_rate_pct(f)
    if rate is None:
        out.append(
            Signal(
                "cash_flow_missing",
                "cash_flow",
                "watch",
                "Add your monthly income and expenses",
                "Without them your savings rate and emergency fund can't be worked out.",
            )
        )
    elif rate >= SAVINGS_GOOD_PCT:
        out.append(
            Signal(
                "savings_rate",
                "cash_flow",
                "good",
                f"You save {rate}% of your income",
                f"That's above the {SAVINGS_GOOD_PCT}% many planners suggest.",
            )
        )
    else:
        out.append(
            Signal(
                "savings_rate",
                "cash_flow",
                "watch" if rate >= SAVINGS_LOW_PCT else "act",
                f"You save {rate}% of your income",
                f"Working towards {SAVINGS_GOOD_PCT}% gives your goals room to grow.",
            )
        )

    months = fund_months(f)
    if months is not None:
        tone: Tone = "good" if months >= FUND_GOOD_MONTHS else "watch" if months >= FUND_LOW_MONTHS else "act"
        out.append(
            Signal(
                "emergency_fund",
                "emergency_fund",
                tone,
                f"Cash covers {months} months of expenses",
                f"You hold {inr(f.liquid_savings)} in cash and savings. "
                + (
                    f"The usual cushion is {FUND_GOOD_MONTHS} months."
                    if tone == "good"
                    else f"Aim for at least {FUND_GOOD_MONTHS} months before investing more."
                ),
            )
        )

    debt = debt_ratio_pct(f)
    if debt is not None and debt > DEBT_WATCH_PCT:
        out.append(
            Signal(
                "debt_ratio",
                "debt",
                "act" if debt > DEBT_ACT_PCT else "watch",
                f"Loans are {debt}% of what you own",
                f"You owe {inr(f.liabilities)} against assets of {inr(f.assets)}. "
                f"Below {DEBT_WATCH_PCT}% leaves more room for surprises.",
            )
        )

    if f.holdings == 0:
        out.append(
            Signal(
                "no_investments",
                "investments",
                "watch",
                "Track your investments",
                "Add your funds, stocks and deposits to see returns and how your money is spread.",
            )
        )

    if f.goals_total == 0:
        out.append(
            Signal(
                "no_goals",
                "goals",
                "watch",
                "Set your first goal",
                "A target and a date turn saving into a monthly number you can act on.",
            )
        )
    elif f.goals_behind or f.goals_overdue:
        late = f.goals_behind + f.goals_overdue
        out.append(
            Signal(
                "goals_behind",
                "goals",
                "act" if f.goals_overdue else "watch",
                f"{late} of {f.goals_total} goals {'is' if late == 1 else 'are'} off track",
                "Raising the monthly amount or moving the date brings them back.",
            )
        )
    else:
        out.append(
            Signal(
                "goals_on_track",
                "goals",
                "good",
                f"All {f.goals_total} goals are on track",
                "At your current contributions each one reaches its target in time.",
            )
        )

    for kind, status in (("health", f.health_cover), ("life", f.life_cover)):
        if status == "none":
            out.append(
                Signal(
                    f"{kind}_cover_none",
                    "insurance",
                    "act",
                    f"No {kind} cover recorded",
                    f"Add your {kind} policy, or see how much cover suits you.",
                )
            )
        elif status == "gap":
            out.append(
                Signal(
                    f"{kind}_cover_gap",
                    "insurance",
                    "watch",
                    f"Your {kind} cover is below what's suggested",
                    "The insurance page shows the gap and how it's worked out.",
                )
            )
    if f.renewals_due:
        out.append(
            Signal(
                "renewals_due",
                "insurance",
                "act",
                f"{f.renewals_due} {'policy needs' if f.renewals_due == 1 else 'policies need'} renewing",
                "Renew before the end date so cover doesn't lapse.",
            )
        )

    if f.tax_saving >= TAX_SAVING_MIN:
        out.append(
            Signal(
                "tax_saving",
                "tax",
                "watch",
                f"You could pay {inr(f.tax_saving)} less tax",
                "The tax planner shows how, using this year's rules.",
            )
        )

    rank = {"act": 0, "watch": 1, "good": 2}
    return sorted(out, key=lambda s: rank[s.tone])
