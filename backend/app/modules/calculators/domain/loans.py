"""Loans and debt: EMI, debt payoff strategies, rent vs buy."""

from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.modules.calculators.domain.core import (
    ZERO,
    CalcInput,
    CalcResult,
    CalculationError,
    Label,
    Months,
    Percent,
    Rate,
    Rupees,
    Years,
    metric,
    monthly,
    pct,
    table,
)


def emi_amount(principal: Decimal, annual_rate_pct: Decimal, months: int) -> Decimal:
    r = monthly(annual_rate_pct)
    if r == 0:
        return principal / months
    growth = (1 + r) ** months
    return principal * r * growth / (growth - 1)


# ---- EMI -------------------------------------------------------------------------------------


class EmiInput(CalcInput):
    loan_amount: Rupees = Field(Decimal(2_500_000), title="Loan amount", gt=0)
    annual_rate_pct: Rate = Field(Decimal("8.5"), title="Interest rate", le=36)
    tenure_months: Months = Field(240, title="Tenure", le=480)


def emi(i: EmiInput) -> CalcResult:
    payment = emi_amount(i.loan_amount, i.annual_rate_pct, i.tenure_months)
    r = monthly(i.annual_rate_pct)
    balance = i.loan_amount
    rows: list[dict[str, Decimal | int | str]] = []
    principal_paid = interest_paid = ZERO
    for m in range(1, i.tenure_months + 1):
        interest = balance * r
        principal_paid += payment - interest
        interest_paid += interest
        balance -= payment - interest
        if m % 12 == 0 or m == i.tenure_months:
            rows.append(
                {
                    "year": (m + 11) // 12,
                    "principal": principal_paid,
                    "interest": interest_paid,
                    "balance": max(ZERO, balance),
                }
            )
            principal_paid = interest_paid = ZERO
    total = payment * i.tenure_months
    return CalcResult(
        metrics=[
            metric("emi", "Monthly EMI", payment, emphasis=True),
            metric("total_interest", "Total interest", total - i.loan_amount),
            metric("total_payment", "Total payment", total),
            metric(
                "interest_share_pct",
                "Interest share of payments",
                (total - i.loan_amount) / total * 100,
                "pct",
            ),
        ],
        tables=[
            table(
                "amortisation",
                "Repayment by year",
                [
                    ("year", "Year", "years"),
                    ("principal", "Principal", "inr"),
                    ("interest", "Interest", "inr"),
                    ("balance", "Balance", "inr"),
                ],
                rows,
                chart="area",
            )
        ],
    )


# ---- Debt repayment --------------------------------------------------------------------------

MAX_PAYOFF_MONTHS = 600


class Debt(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Label = Field(title="Name")
    balance: Rupees = Field(title="Balance", gt=0)
    annual_rate_pct: Rate = Field(title="Interest rate")
    minimum_payment: Rupees = Field(title="Minimum monthly payment", gt=0)


class DebtRepaymentInput(CalcInput):
    debts: list[Debt] = Field(
        default_factory=lambda: [
            Debt(
                name="Credit card",
                balance=Decimal(80_000),
                annual_rate_pct=Decimal(36),
                minimum_payment=Decimal(4_000),
            ),
            Debt(
                name="Personal loan",
                balance=Decimal(300_000),
                annual_rate_pct=Decimal(14),
                minimum_payment=Decimal(10_000),
            ),
        ],
        title="Debts",
        min_length=1,
        max_length=20,
    )
    extra_monthly_payment: Rupees = Field(Decimal(5_000), title="Extra paid each month")
    strategy: Literal["avalanche", "snowball"] = Field(
        "avalanche",
        title="Strategy",
        description="Avalanche clears the highest rate first; snowball clears the smallest balance first.",
    )


Strategy = Literal["avalanche", "snowball", "minimum"]


def _simulate(debts: list[Debt], extra: Decimal, strategy: Strategy) -> tuple[int, Decimal, dict[int, int]]:
    """Months to clear everything, total interest, and the month each debt is cleared.
    Avalanche and snowball roll freed-up minimums into the target debt; minimum-only does not."""
    order = sorted(
        range(len(debts)),
        key=lambda k: -debts[k].annual_rate_pct if strategy == "avalanche" else debts[k].balance,
    )
    balances = [d.balance for d in debts]
    budget = sum((d.minimum_payment for d in debts), ZERO) + (extra if strategy != "minimum" else ZERO)
    total_interest, month = ZERO, 0
    cleared: dict[int, int] = {}
    while any(balances):
        month += 1
        if month > MAX_PAYOFF_MONTHS:
            raise CalculationError("These payments would take more than 50 years to clear the debt")
        for k, d in enumerate(debts):
            interest = balances[k] * monthly(d.annual_rate_pct)
            balances[k] += interest
            total_interest += interest
        available = budget
        for k, d in enumerate(debts):
            pay = min(d.minimum_payment, balances[k], available)
            balances[k] -= pay
            available -= pay
        if strategy != "minimum":
            for k in order:
                pay = min(balances[k], available)
                balances[k] -= pay
                available -= pay
        for k in range(len(debts)):
            if not balances[k] and k not in cleared:
                cleared[k] = month
    return month, total_interest, cleared


def debt_repayment(i: DebtRepaymentInput) -> CalcResult:
    monthly_interest = sum((d.balance * monthly(d.annual_rate_pct) for d in i.debts), ZERO)
    if sum((d.minimum_payment for d in i.debts), ZERO) + i.extra_monthly_payment <= monthly_interest:
        raise CalculationError("Your monthly payments don't cover the interest, so the debt keeps growing")

    months, interest, cleared = _simulate(i.debts, i.extra_monthly_payment, i.strategy)
    compare: list[dict[str, Decimal | int | str]] = []
    baseline: Decimal | None = None
    for s in ("avalanche", "snowball", "minimum"):
        try:
            m, t, _ = _simulate(i.debts, i.extra_monthly_payment, s)
        except CalculationError:
            continue
        compare.append(
            {"strategy": s.capitalize() if s != "minimum" else "Minimums only", "months": m, "interest": t}
        )
        if s == "minimum":
            baseline = t
    total_balance = sum((d.balance for d in i.debts), ZERO)
    return CalcResult(
        metrics=[
            metric("months_to_debt_free", "Months to debt-free", months, "months", emphasis=True),
            metric("total_interest", "Total interest", interest),
            metric("total_paid", "Total paid", total_balance + interest),
            metric(
                "interest_saved",
                "Interest saved vs minimums only",
                baseline - interest if baseline is not None else "Minimums alone never clear it",
                "inr" if baseline is not None else "text",
            ),
        ],
        tables=[
            table(
                "payoff",
                "Payoff order",
                [("debt", "Debt", "text"), ("month", "Cleared in month", "months")],
                [
                    {"debt": i.debts[k].name, "month": m}
                    for k, m in sorted(cleared.items(), key=lambda x: x[1])
                ],
            ),
            table(
                "compare",
                "Strategies compared",
                [
                    ("strategy", "Strategy", "text"),
                    ("months", "Months", "months"),
                    ("interest", "Interest", "inr"),
                ],
                compare,
                chart="bar",
            ),
        ],
    )


# ---- Rent vs buy -----------------------------------------------------------------------------


class RentVsBuyInput(CalcInput):
    home_price: Rupees = Field(Decimal(8_000_000), title="Home price", gt=0)
    down_payment_pct: Percent = Field(Decimal(20), title="Down payment", ge=10)
    loan_rate_pct: Rate = Field(Decimal("8.5"), title="Home loan rate", le=20)
    loan_tenure_years: Years = Field(20, title="Loan tenure", le=30)
    upfront_costs_pct: Rate = Field(Decimal(7), title="Stamp duty, registration and other costs", le=15)
    maintenance_pct: Rate = Field(Decimal(1), title="Yearly maintenance and tax (% of home value)", le=5)
    appreciation_pct: Rate = Field(Decimal(5), title="Yearly home price growth")
    monthly_rent: Rupees = Field(Decimal(25_000), title="Monthly rent for a similar home", gt=0)
    rent_increase_pct: Rate = Field(Decimal(5), title="Yearly rent increase")
    investment_return_pct: Rate = Field(Decimal(10), title="Return on invested savings")
    horizon_years: Years = Field(15, title="Compare over", le=30)


def rent_vs_buy(i: RentVsBuyInput) -> CalcResult:
    """Compares net worth at the horizon. Both households spend the same each month: whoever pays
    less (rent vs EMI + upkeep) invests the difference, and the renter invests the buyer's upfront cash."""
    r = monthly(i.investment_return_pct)
    down = i.home_price * pct(i.down_payment_pct)
    loan = i.home_price - down
    n_loan = i.loan_tenure_years * 12
    payment = emi_amount(loan, i.loan_rate_pct, n_loan)
    loan_r = monthly(i.loan_rate_pct)

    home_value, balance, rent = i.home_price, loan, i.monthly_rent
    renter = down + i.home_price * pct(i.upfront_costs_pct)
    buyer = ZERO
    rows: list[dict[str, Decimal | int | str]] = []
    for m in range(1, i.horizon_years * 12 + 1):
        emi_now = payment if m <= n_loan else ZERO
        if emi_now:
            balance -= emi_now - balance * loan_r
        owner_cost = emi_now + home_value * pct(i.maintenance_pct) / 12
        diff = owner_cost - rent
        renter = (renter + max(ZERO, diff)) * (1 + r)
        buyer = (buyer + max(ZERO, -diff)) * (1 + r)
        if m % 12 == 0:
            home_value *= 1 + pct(i.appreciation_pct)
            rent *= 1 + pct(i.rent_increase_pct)
            rows.append({"year": m // 12, "buy": home_value - max(ZERO, balance) + buyer, "rent": renter})
    buy_nw, rent_nw = Decimal(rows[-1]["buy"]), Decimal(rows[-1]["rent"])
    return CalcResult(
        metrics=[
            metric("emi", "Home loan EMI", payment),
            metric("buy_net_worth", "Net worth if you buy", buy_nw),
            metric("rent_net_worth", "Net worth if you rent and invest", rent_nw),
            metric(
                "verdict",
                "Better choice over this period",
                "Buying" if buy_nw >= rent_nw else "Renting",
                "text",
                emphasis=True,
            ),
            metric("difference", "Difference", abs(buy_nw - rent_nw)),
        ],
        tables=[
            table(
                "net_worth",
                "Net worth by year",
                [("year", "Year", "years"), ("buy", "Buy", "inr"), ("rent", "Rent and invest", "inr")],
                rows,
                chart="area",
            )
        ],
        notes=[
            "Ignores selling costs and home-loan tax deductions (sections 24(b) and 80C, old regime only).",
            "Buying also brings stability and control that this comparison doesn't price.",
        ],
    )
