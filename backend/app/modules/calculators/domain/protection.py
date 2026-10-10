"""Safety nets: emergency fund, life cover, term insurance, financial health score.

The scoring rules here are rules of thumb, not regulation. Each one is spelled out in the result
notes so users can see why they got a number.
"""

from decimal import Decimal
from typing import Literal, Self

from pydantic import Field, model_validator

from app.modules.calculators.domain.core import (
    ZERO,
    Age,
    CalcInput,
    CalcResult,
    Rate,
    Rupees,
    Years,
    metric,
    pct,
    pv_annuity_due,
    real_rate,
    table,
)

# ---- Emergency fund --------------------------------------------------------------------------

_BASE_MONTHS = {"stable": 6, "variable": 9, "self_employed": 12}
MAX_DEPENDENT_MONTHS = 3


class EmergencyFundInput(CalcInput):
    monthly_essential_expenses: Rupees = Field(Decimal(40_000), title="Essential monthly expenses", gt=0)
    monthly_emis: Rupees = Field(Decimal(0), title="Monthly EMIs")
    income_stability: Literal["stable", "variable", "self_employed"] = Field(
        "stable",
        title="Income",
        json_schema_extra={
            "options": {
                "stable": "Stable salary",
                "variable": "Variable income",
                "self_employed": "Self-employed",
            }
        },
    )
    dependents: int = Field(0, title="Dependents", ge=0, le=10)
    current_fund: Rupees = Field(Decimal(0), title="Emergency savings so far")
    months_to_build: int = Field(12, title="Build it over", ge=1, le=60, json_schema_extra={"unit": "months"})


def emergency_fund(i: EmergencyFundInput) -> CalcResult:
    months = _BASE_MONTHS[i.income_stability] + min(i.dependents, MAX_DEPENDENT_MONTHS)
    monthly_need = i.monthly_essential_expenses + i.monthly_emis
    target = monthly_need * months
    gap = max(ZERO, target - i.current_fund)
    return CalcResult(
        metrics=[
            metric("months_recommended", "Months of cover recommended", months, "months"),
            metric("target", "Emergency fund target", target, emphasis=True),
            metric("months_covered", "Months covered today", i.current_fund / monthly_need, "months"),
            metric("gap", "Still to save", gap),
            metric(
                "monthly_saving", f"Save each month for {i.months_to_build} months", gap / i.months_to_build
            ),
        ],
        notes=[
            "Rule of thumb: 6 months for a stable salary, 9 for variable income, 12 if self-employed, "
            "plus a month per dependent (up to 3).",
            "Keep it in a savings account, sweep FD or liquid fund you can reach within a day.",
        ],
    )


# ---- Life cover (needs-based) ----------------------------------------------------------------


class InsuranceNeedsInput(CalcInput):
    annual_family_expenses: Rupees = Field(
        Decimal(600_000), title="Family's yearly expenses without you", gt=0
    )
    years_of_support: Years = Field(25, title="Years your family needs support", le=50)
    inflation_pct: Rate = Field(Decimal(6), title="Inflation")
    return_on_cover_pct: Rate = Field(Decimal(7), title="Return the payout can earn")
    outstanding_loans: Rupees = Field(Decimal(2_000_000), title="Outstanding loans")
    future_goals: Rupees = Field(
        Decimal(2_000_000), title="Goals to fund (education, marriage) in today's money"
    )
    existing_cover: Rupees = Field(Decimal(0), title="Life cover you already have")
    existing_investments: Rupees = Field(Decimal(500_000), title="Investments the family could use")


def insurance_needs(i: InsuranceNeedsInput) -> CalcResult:
    rr = real_rate(pct(i.return_on_cover_pct), pct(i.inflation_pct))
    income_replacement = pv_annuity_due(i.annual_family_expenses, rr, i.years_of_support)
    need = max(ZERO, income_replacement + i.outstanding_loans + i.future_goals - i.existing_investments)
    return CalcResult(
        metrics=[
            metric("income_replacement", "To replace household expenses", income_replacement),
            metric("total_need", "Total life cover needed", need),
            metric(
                "additional_cover",
                "Additional cover to buy",
                max(ZERO, need - i.existing_cover),
                emphasis=True,
            ),
        ],
        notes=[
            "Expenses grow with inflation and the payout earns the stated return, so they are discounted "
            "at the real rate.",
            "Health insurance is separate: life cover does not pay hospital bills.",
        ],
    )


# ---- Term insurance --------------------------------------------------------------------------


def _income_multiple(age: int) -> int:
    if age <= 35:
        return 20
    if age <= 45:
        return 15
    if age <= 55:
        return 12
    return 10


class TermInsuranceInput(CalcInput):
    age: Age = Field(30, title="Your age", ge=18, le=65)
    annual_income: Rupees = Field(Decimal(1_200_000), title="Yearly income", gt=0)
    outstanding_loans: Rupees = Field(Decimal(0), title="Outstanding loans")
    existing_cover: Rupees = Field(Decimal(0), title="Life cover you already have")
    cover_until_age: Age = Field(65, title="Cover until age", ge=40, le=85)

    @model_validator(mode="after")
    def _ordered(self) -> Self:
        if self.cover_until_age <= self.age:
            raise ValueError("Cover must run past your current age")
        return self


def term_insurance(i: TermInsuranceInput) -> CalcResult:
    multiple = _income_multiple(i.age)
    recommended = i.annual_income * multiple + i.outstanding_loans
    return CalcResult(
        metrics=[
            metric("recommended_cover", "Recommended cover", recommended, emphasis=True),
            metric("additional_cover", "Additional cover to buy", max(ZERO, recommended - i.existing_cover)),
            metric("policy_term", "Policy term", i.cover_until_age - i.age, "years"),
            metric("income_multiple", "Income multiple used", multiple, "number"),
        ],
        notes=[
            "Rule of thumb: 20× income up to 35, 15× to 45, 12× to 55 and 10× after, plus loans. "
            "Use the life cover calculator for a needs-based figure.",
            "No premium estimate is shown: premiums depend on your health, habits and the insurer's "
            "underwriting. Compare quotes from IRDAI-registered insurers.",
        ],
    )


# ---- Financial health score ------------------------------------------------------------------


class FinancialHealthInput(CalcInput):
    age: Age = Field(30, title="Your age", ge=18)
    monthly_income: Rupees = Field(Decimal(100_000), title="Monthly take-home income", gt=0)
    monthly_expenses: Rupees = Field(Decimal(50_000), title="Monthly expenses (excluding EMIs)")
    monthly_emis: Rupees = Field(Decimal(15_000), title="Monthly EMIs")
    emergency_fund: Rupees = Field(Decimal(200_000), title="Emergency savings")
    total_investments: Rupees = Field(Decimal(500_000), title="Investments (excluding your home)")
    life_cover: Rupees = Field(Decimal(10_000_000), title="Life cover")
    has_health_insurance: bool = Field(True, title="I have health insurance")


def _scale(value: Decimal, full_at: Decimal, points: int) -> Decimal:
    """0 at or below 0, `points` at or above `full_at`, linear between."""
    if full_at <= 0:
        return Decimal(points)
    return Decimal(points) * min(max(value / full_at, ZERO), Decimal(1))


def financial_health(i: FinancialHealthInput) -> CalcResult:
    annual_income = i.monthly_income * 12
    outflow = i.monthly_expenses + i.monthly_emis
    savings_rate = (i.monthly_income - outflow) / i.monthly_income
    fund_months = i.emergency_fund / outflow if outflow else Decimal(12)
    debt_ratio = i.monthly_emis / i.monthly_income
    target_multiple = max(1, (i.age - 20) // 5)
    # (area, points earned, points available, advice shown when under 60% of available)
    components = [
        (
            "Savings rate",
            _scale(savings_rate, Decimal("0.30"), 25),
            25,
            "Aim to save at least 30% of take-home pay.",
        ),
        (
            "Emergency fund",
            _scale(fund_months, Decimal(6), 20),
            20,
            "Build 6 months of expenses and EMIs in liquid savings.",
        ),
        (
            "Debt burden",
            _scale(Decimal("0.50") - debt_ratio, Decimal("0.30"), 20),
            20,
            "Keep EMIs under 20% of take-home pay; above 50% scores zero.",
        ),
        (
            "Life cover",
            _scale(i.life_cover, annual_income * 10, 10),
            10,
            "Hold life cover of at least 10 times yearly income if anyone depends on you.",
        ),
        (
            "Health insurance",
            Decimal(10 if i.has_health_insurance else 0),
            10,
            "Get a health policy for yourself and your family.",
        ),
        (
            "Investments",
            _scale(i.total_investments, annual_income * target_multiple, 15),
            15,
            f"For your age, aim for investments of about {target_multiple}× yearly income.",
        ),
    ]
    score = sum((c[1] for c in components), ZERO)
    grade = (
        "Excellent"
        if score >= 80
        else "Good"
        if score >= 60
        else "Fair"
        if score >= 40
        else "Needs attention"
    )
    return CalcResult(
        metrics=[
            metric("score", "Financial health score", score, "number", emphasis=True),
            metric("grade", "Rating", grade, "text"),
            metric("savings_rate_pct", "Savings rate", savings_rate * 100, "pct"),
            metric("emergency_months", "Months of emergency cover", fund_months, "months"),
        ],
        tables=[
            table(
                "components",
                "How the score adds up",
                [("component", "Area", "text"), ("score", "Score", "number"), ("max", "Out of", "number")],
                [{"component": c[0], "score": c[1], "max": c[2]} for c in components],
                chart="bar",
            )
        ],
        notes=[c[3] for c in components if c[1] < Decimal("0.6") * c[2]],
    )
