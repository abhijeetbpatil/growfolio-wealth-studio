"""Retirement corpus, pension gap and FIRE."""

from decimal import Decimal
from typing import Self

from pydantic import Field, model_validator

from app.modules.calculators.domain.core import (
    ZERO,
    Age,
    CalcInput,
    CalcResult,
    Kind,
    Rate,
    Rupees,
    fv_annuity_due,
    metric,
    monthly,
    payment_for_fv,
    pct,
    pv_annuity_due,
    real_rate,
    table,
)


def _retirement_plan(
    *,
    current_age: int,
    retirement_age: int,
    life_expectancy: int,
    monthly_need_today: Decimal,
    inflation_pct: Decimal,
    pre_return_pct: Decimal,
    post_return_pct: Decimal,
    savings: Decimal,
    monthly_investment: Decimal,
) -> tuple[list[tuple[str, str, Decimal]], list[dict[str, Decimal | int | str]]]:
    years = retirement_age - current_age
    n = years * 12
    r_pre = monthly(pre_return_pct)
    need_at_retirement = monthly_need_today * (1 + pct(inflation_pct)) ** years
    # Withdrawals rise with inflation, so discount them at the real monthly rate. The exact form
    # (1+r)/(1+i)-1 stays correct when return equals inflation (rate 0 -> plain sum).
    r_real = real_rate(monthly(post_return_pct), monthly(inflation_pct))
    corpus_needed = pv_annuity_due(need_at_retirement, r_real, (life_expectancy - retirement_age) * 12)
    projected = savings * (1 + r_pre) ** n + fv_annuity_due(monthly_investment, r_pre, n)
    gap = max(ZERO, corpus_needed - projected)
    extra_sip = payment_for_fv(gap, r_pre, n)
    metrics = [
        ("need_at_retirement", "Monthly need at retirement", need_at_retirement),
        ("corpus_needed", "Corpus needed", corpus_needed),
        ("projected_corpus", "Your savings will grow to", projected),
        ("gap", "Shortfall", gap),
        ("additional_monthly_sip", "Extra monthly investment needed", extra_sip),
    ]
    rows: list[dict[str, Decimal | int | str]] = [
        {
            "age": current_age + y,
            "current_plan": savings * (1 + r_pre) ** (12 * y)
            + fv_annuity_due(monthly_investment, r_pre, 12 * y),
            "with_extra": savings * (1 + r_pre) ** (12 * y)
            + fv_annuity_due(monthly_investment + extra_sip, r_pre, 12 * y),
        }
        for y in range(1, years + 1)
    ]
    return metrics, rows


_ROWS: list[tuple[str, str, Kind]] = [
    ("age", "Age", "years"),
    ("current_plan", "Current plan", "inr"),
    ("with_extra", "With extra SIP", "inr"),
]


class _Horizon(CalcInput):
    current_age: Age = Field(30, title="Current age", ge=18, le=80)
    retirement_age: Age = Field(60, title="Retirement age", ge=30, le=85)
    life_expectancy: Age = Field(85, title="Plan until age", ge=40)

    @model_validator(mode="after")
    def _ordered(self) -> Self:
        if not self.current_age < self.retirement_age < self.life_expectancy:
            raise ValueError("Ages must run current < retirement < plan-until")
        return self


class RetirementInput(_Horizon):
    monthly_expenses: Rupees = Field(Decimal(50_000), title="Monthly expenses today", gt=0)
    inflation_pct: Rate = Field(Decimal(6), title="Inflation")
    pre_retirement_return_pct: Rate = Field(Decimal(12), title="Return before retirement")
    post_retirement_return_pct: Rate = Field(Decimal(7), title="Return after retirement")
    current_savings: Rupees = Field(Decimal(500_000), title="Retirement savings so far")
    monthly_investment: Rupees = Field(Decimal(10_000), title="Current monthly investment")


def retirement(i: RetirementInput) -> CalcResult:
    m, rows = _retirement_plan(
        current_age=i.current_age,
        retirement_age=i.retirement_age,
        life_expectancy=i.life_expectancy,
        monthly_need_today=i.monthly_expenses,
        inflation_pct=i.inflation_pct,
        pre_return_pct=i.pre_retirement_return_pct,
        post_return_pct=i.post_retirement_return_pct,
        savings=i.current_savings,
        monthly_investment=i.monthly_investment,
    )
    return CalcResult(
        metrics=[metric(k, label, v, emphasis=k == "corpus_needed") for k, label, v in m],
        tables=[table("projection", "Projected savings", _ROWS, rows, chart="area")],
        notes=[
            "Withdrawals rise with inflation each month until the plan-until age, then the corpus is spent."
        ],
    )


class PensionGapInput(_Horizon):
    desired_monthly_income: Rupees = Field(
        Decimal(60_000), title="Monthly income you want (today's money)", gt=0
    )
    expected_monthly_pension: Rupees = Field(
        Decimal(15_000),
        title="Expected pension (today's money)",
        description="EPS, NPS annuity or a government pension.",
    )
    inflation_pct: Rate = Field(Decimal(6), title="Inflation")
    pre_retirement_return_pct: Rate = Field(Decimal(12), title="Return before retirement")
    post_retirement_return_pct: Rate = Field(Decimal(7), title="Return after retirement")
    current_savings: Rupees = Field(Decimal(500_000), title="Retirement savings so far")
    monthly_investment: Rupees = Field(Decimal(10_000), title="Current monthly investment")


def pension_gap(i: PensionGapInput) -> CalcResult:
    income_gap = max(ZERO, i.desired_monthly_income - i.expected_monthly_pension)
    m, rows = _retirement_plan(
        current_age=i.current_age,
        retirement_age=i.retirement_age,
        life_expectancy=i.life_expectancy,
        monthly_need_today=income_gap,
        inflation_pct=i.inflation_pct,
        pre_return_pct=i.pre_retirement_return_pct,
        post_return_pct=i.post_retirement_return_pct,
        savings=i.current_savings,
        monthly_investment=i.monthly_investment,
    )
    return CalcResult(
        metrics=[
            metric("pension_gap", "Monthly income gap (today's money)", income_gap, emphasis=True),
            *(metric(k, label, v) for k, label, v in m if k != "need_at_retirement"),
        ],
        tables=[table("projection", "Projected savings", _ROWS, rows, chart="area")],
        notes=[
            "Assumes the pension rises with inflation (as with dearness relief). A fixed pension "
            "would leave a larger gap later in retirement."
        ],
    )


# ---- FIRE ------------------------------------------------------------------------------------

MAX_FIRE_YEARS = 70


class FireInput(CalcInput):
    current_age: Age = Field(30, title="Current age", ge=18, le=80)
    annual_expenses: Rupees = Field(Decimal(600_000), title="Yearly expenses", gt=0)
    current_investments: Rupees = Field(Decimal(1_000_000), title="Investments so far")
    annual_savings: Rupees = Field(Decimal(400_000), title="Yearly savings")
    annual_return_pct: Rate = Field(Decimal(10), title="Expected annual return")
    inflation_pct: Rate = Field(Decimal(6), title="Inflation")
    withdrawal_rate_pct: Rate = Field(Decimal(4), title="Safe withdrawal rate", ge=2, le=6)
    target_retirement_age: Age = Field(60, title="Traditional retirement age", ge=30)


def fire(i: FireInput) -> CalcResult:
    # Everything in today's money: grow at the real return, add savings at each year end.
    rr = real_rate(pct(i.annual_return_pct), pct(i.inflation_pct))
    target = i.annual_expenses / pct(i.withdrawal_rate_pct)
    balance, years = i.current_investments, 0
    rows: list[dict[str, Decimal | int | str]] = []
    while balance < target and years < MAX_FIRE_YEARS:
        balance = balance * (1 + rr) + i.annual_savings
        years += 1
        rows.append({"age": i.current_age + years, "portfolio": balance, "target": target})
    reached = balance >= target
    coast_years = i.target_retirement_age - i.current_age
    metrics = [
        metric("fire_number", "FIRE number (today's money)", target, emphasis=True),
        metric(
            "years_to_fire",
            "Years to financial independence",
            years if reached else "Over 70 years",
            "years" if reached else "text",
        ),
        metric(
            "fire_age",
            "Age at financial independence",
            i.current_age + years if reached else "—",
            "number" if reached else "text",
        ),
        metric(
            "fire_number_nominal",
            "FIRE number in future rupees",
            target * (1 + pct(i.inflation_pct)) ** years,
        ),
    ]
    if coast_years > 0:
        metrics.append(
            metric(
                "coast_fire_number",
                f"Coast FIRE number (retire at {i.target_retirement_age})",
                target / (1 + rr) ** coast_years,
            )
        )
    return CalcResult(
        metrics=metrics,
        tables=[
            table(
                "projection",
                "Portfolio in today's money",
                [
                    ("age", "Age", "years"),
                    ("portfolio", "Portfolio", "inr"),
                    ("target", "FIRE number", "inr"),
                ],
                rows,
                chart="area",
            )
        ],
        notes=[
            "FIRE number = yearly expenses ÷ withdrawal rate, in today's money.",
            "Coast FIRE is what you need invested now to reach the FIRE number by the traditional "
            "retirement age without saving more.",
        ],
    )
