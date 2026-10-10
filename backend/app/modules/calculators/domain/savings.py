"""Fixed-income and statutory schemes: FD, RD, PPF, EPF, NPS, gratuity, savings goals."""

from decimal import Decimal
from typing import Literal, Self

from pydantic import Field, model_validator

from app.modules.calculators.domain.core import (
    ZERO,
    Age,
    CalcInput,
    CalcResult,
    Months,
    Percent,
    Rate,
    Rupees,
    Years,
    metric,
    monthly,
    payment_for_fv,
    pct,
    table,
)

CESS = Decimal("1.04")  # 4% health & education cess on income tax


# ---- Fixed deposit ---------------------------------------------------------------------------

_FD_FREQUENCY = {"monthly": 12, "quarterly": 4, "half-yearly": 2, "yearly": 1}


class FdInput(CalcInput):
    principal: Rupees = Field(Decimal(100_000), title="Deposit amount", gt=0)
    annual_rate_pct: Rate = Field(Decimal(7), title="Interest rate", le=15)
    tenure_months: Months = Field(36, title="Tenure", le=120)
    compounding: Literal["monthly", "quarterly", "half-yearly", "yearly"] = Field(
        "quarterly", title="Compounding"
    )


def fd(i: FdInput) -> CalcResult:
    k = _FD_FREQUENCY[i.compounding]
    value = i.principal * (1 + pct(i.annual_rate_pct) / k) ** (Decimal(k * i.tenure_months) / 12)
    return CalcResult(
        metrics=[
            metric("principal", "Deposit", i.principal),
            metric("interest", "Interest earned", value - i.principal),
            metric("maturity_value", "Maturity value", value, emphasis=True),
        ],
        notes=[
            "Banks often pay simple interest for a part quarter, so the bank's figure can differ slightly.",
            "Interest is taxed at your slab. Banks deduct 10% TDS once a year's interest crosses ₹50,000 "
            "(₹1 lakh for senior citizens).",
        ],
    )


# ---- Recurring deposit -----------------------------------------------------------------------


class RdInput(CalcInput):
    monthly_deposit: Rupees = Field(Decimal(5_000), title="Monthly deposit", gt=0)
    annual_rate_pct: Rate = Field(Decimal(7), title="Interest rate", le=15)
    tenure_months: Months = Field(24, title="Tenure", ge=6, le=120)


def rd(i: RdInput) -> CalcResult:
    # Indian banks compound RDs quarterly; the deposit made in month k earns for (n - k + 1) months.
    q = 1 + pct(i.annual_rate_pct) / 4
    n = i.tenure_months
    value = sum((i.monthly_deposit * q ** (Decimal(n - k + 1) / 3) for k in range(1, n + 1)), ZERO)
    deposited = i.monthly_deposit * n
    return CalcResult(
        metrics=[
            metric("deposited", "Total deposited", deposited),
            metric("interest", "Interest earned", value - deposited),
            metric("maturity_value", "Maturity value", value, emphasis=True),
        ],
        notes=["Interest compounds quarterly. It is taxed at your slab and attracts TDS like an FD."],
    )


# ---- PPF -------------------------------------------------------------------------------------

PPF_MAX = Decimal(150_000)


class PpfInput(CalcInput):
    yearly_contribution: Rupees = Field(Decimal(150_000), title="Yearly contribution", ge=500, le=PPF_MAX)
    annual_rate_pct: Rate = Field(Decimal("7.1"), title="Interest rate", le=15)
    years: Years = Field(15, title="Period", ge=15, le=50, description="15 years, extendable in blocks of 5.")
    current_balance: Rupees = Field(Decimal(0), title="Current balance")
    tax_slab_pct: Rate = Field(Decimal(30), title="Your income tax slab (old regime)", le=30)

    @model_validator(mode="after")
    def _blocks_of_five(self) -> Self:
        if (self.years - 15) % 5:
            raise ValueError("PPF runs 15 years and extends in blocks of 5 years")
        return self


def ppf(i: PpfInput) -> CalcResult:
    r = pct(i.annual_rate_pct)
    balance = i.current_balance
    rows: list[dict[str, Decimal | int | str]] = []
    for y in range(1, i.years + 1):
        # Deposited by 5 April, so the contribution earns the full year's interest.
        interest = (balance + i.yearly_contribution) * r
        rows.append(
            {
                "year": y,
                "contribution": i.yearly_contribution,
                "interest": interest,
                "balance": balance + i.yearly_contribution + interest,
            }
        )
        balance += i.yearly_contribution + interest
    contributed = i.yearly_contribution * i.years
    # Only the year's contribution is deductible under 80C (old balance never is), capped at ₹1.5 lakh.
    tax_saved = min(i.yearly_contribution, PPF_MAX) * pct(i.tax_slab_pct) * CESS * i.years
    return CalcResult(
        metrics=[
            metric("contributed", "Total contributed", contributed),
            metric("interest", "Interest earned", balance - contributed - i.current_balance),
            metric("maturity_value", "Maturity value", balance, emphasis=True),
            metric("tax_saved", "Tax saved under 80C", tax_saved),
        ],
        tables=[
            table(
                "schedule",
                "Year by year",
                [
                    ("year", "Year", "years"),
                    ("contribution", "Contribution", "inr"),
                    ("interest", "Interest", "inr"),
                    ("balance", "Balance", "inr"),
                ],
                rows,
                chart="area",
            )
        ],
        notes=[
            "PPF interest and maturity are tax-free.",
            "The 80C deduction applies only under the old regime and is shared with EPF, ELSS, life "
            "insurance and others, up to ₹1.5 lakh a year in total.",
            "The rate is reset every quarter by the government; this assumes it stays constant.",
        ],
    )


# ---- EPF -------------------------------------------------------------------------------------

EPS_WAGE_CEILING = Decimal(15_000)
EPS_SHARE = Decimal("0.0833")
EMPLOYER_SHARE = Decimal("0.12")


class EpfInput(CalcInput):
    monthly_basic_da: Rupees = Field(Decimal(50_000), title="Monthly basic pay + DA", gt=0)
    current_age: Age = Field(30, title="Current age", ge=18, le=57)
    retirement_age: Age = Field(58, title="Retirement age", ge=19, le=60)
    current_balance: Rupees = Field(Decimal(0), title="Current EPF balance")
    employee_contribution_pct: Percent = Field(
        Decimal(12), title="Your contribution", ge=12, description="Above 12% is voluntary PF (VPF)."
    )
    annual_salary_increase_pct: Rate = Field(Decimal(5), title="Yearly salary increase")
    interest_rate_pct: Rate = Field(Decimal("8.25"), title="EPF interest rate", le=15)
    eps_member: bool = Field(
        True,
        title="Member of the pension scheme (EPS)",
        description="Off if you joined after Sept 2014 earning over ₹15,000 basic.",
    )

    @model_validator(mode="after")
    def _retire_later(self) -> Self:
        if self.retirement_age <= self.current_age:
            raise ValueError("Retirement age must be after your current age")
        return self


def epf(i: EpfInput) -> CalcResult:
    r = monthly(i.interest_rate_pct)
    balance, wage = i.current_balance, i.monthly_basic_da
    total_employee = total_employer = total_eps = total_interest = ZERO
    rows: list[dict[str, Decimal | int | str]] = []
    for y in range(1, i.retirement_age - i.current_age + 1):
        employee = wage * pct(i.employee_contribution_pct)
        eps = min(wage, EPS_WAGE_CEILING) * EPS_SHARE if i.eps_member else ZERO
        employer = wage * EMPLOYER_SHARE - eps
        interest = ZERO
        for _ in range(12):
            balance += employee + employer
            interest += balance * r  # on the monthly running balance...
        balance += interest  # ...but credited once, at year end
        total_employee += employee * 12
        total_employer += employer * 12
        total_eps += eps * 12
        total_interest += interest
        rows.append({"year": y, "age": i.current_age + y, "interest": interest, "balance": balance})
        wage *= 1 + pct(i.annual_salary_increase_pct)
    return CalcResult(
        metrics=[
            metric("employee_contributions", "Your contributions", total_employee),
            metric("employer_contributions", "Employer contributions to EPF", total_employer),
            metric("interest", "Interest earned", total_interest),
            metric("maturity_value", "EPF corpus at retirement", balance, emphasis=True),
            metric("eps_contributions", "Employer contributions to EPS (pension)", total_eps),
        ],
        tables=[
            table(
                "schedule",
                "Year by year",
                [("age", "Age", "years"), ("interest", "Interest", "inr"), ("balance", "Balance", "inr")],
                rows,
                chart="area",
            )
        ],
        notes=[
            "Of the employer's 12%, 8.33% of basic pay up to ₹15,000 goes to the pension scheme (EPS), "
            "not your EPF balance. EPS pays a monthly pension after 10 years of service.",
            "Interest is calculated on the monthly running balance and credited once a year.",
            "Interest on your own contributions above ₹2.5 lakh a year is taxable.",
        ],
    )


# ---- NPS -------------------------------------------------------------------------------------

NPS_TAX_FREE_LUMPSUM = Decimal("0.60")


class NpsInput(CalcInput):
    monthly_contribution: Rupees = Field(Decimal(5_000), title="Monthly contribution", gt=0)
    current_age: Age = Field(30, title="Current age", ge=18, le=69)
    retirement_age: Age = Field(60, title="Retirement age", ge=60, le=75)
    annual_step_up_pct: Rate = Field(Decimal(0), title="Yearly step-up")
    annual_return_pct: Rate = Field(Decimal(10), title="Expected annual return")
    current_corpus: Rupees = Field(Decimal(0), title="Current NPS balance")
    annuity_pct: Percent = Field(Decimal(40), title="Share used to buy an annuity", ge=20)
    annuity_rate_pct: Rate = Field(Decimal(6), title="Expected annuity rate", le=15)

    @model_validator(mode="after")
    def _retire_later(self) -> Self:
        if self.retirement_age <= self.current_age:
            raise ValueError("Retirement age must be after your current age")
        return self


def nps(i: NpsInput) -> CalcResult:
    r = monthly(i.annual_return_pct)
    corpus, invested, payment = i.current_corpus, i.current_corpus, i.monthly_contribution
    for _ in range(i.retirement_age - i.current_age):
        for _ in range(12):
            corpus = (corpus + payment) * (1 + r)
            invested += payment
        payment *= 1 + pct(i.annual_step_up_pct)
    annuity = corpus * pct(i.annuity_pct)
    lump = corpus - annuity
    taxable_lump = max(ZERO, lump - corpus * NPS_TAX_FREE_LUMPSUM)
    return CalcResult(
        metrics=[
            metric("invested", "Total invested", invested),
            metric("corpus", "Corpus at retirement", corpus),
            metric("lumpsum", "Lump sum you can withdraw", lump),
            metric("annuity_corpus", "Used to buy an annuity", annuity),
            metric(
                "monthly_pension",
                "Estimated monthly pension",
                annuity * pct(i.annuity_rate_pct) / 12,
                emphasis=True,
            ),
            metric("taxable_lumpsum", "Taxable part of the lump sum", taxable_lump),
        ],
        notes=[
            "Up to 60% of the corpus taken as a lump sum is tax-free; annuity income is taxed at your slab.",
            "Exit rules set a minimum share that must buy an annuity. Check current PFRDA rules for your "
            "sector before you plan.",
            "Your own contributions get an extra ₹50,000 deduction under 80CCD(1B) in the old regime.",
        ],
    )


# ---- Gratuity --------------------------------------------------------------------------------

GRATUITY_CEILING = {"private_covered": Decimal(2_000_000), "government": Decimal(2_500_000)}
GRATUITY_TAX_EXEMPT_PRIVATE = Decimal(2_000_000)


class GratuityInput(CalcInput):
    monthly_basic_da: Rupees = Field(Decimal(50_000), title="Last drawn basic pay + DA", gt=0)
    years_of_service: int = Field(
        10, title="Completed years of service", ge=0, le=60, json_schema_extra={"unit": "years"}
    )
    extra_months: int = Field(
        0, title="Extra months beyond the last full year", ge=0, le=11, json_schema_extra={"unit": "months"}
    )
    employer_type: Literal["private_covered", "private_not_covered", "government"] = Field(
        "private_covered",
        title="Employer",
        description="Covered means the employer falls under the Payment of Gratuity Act, 1972.",
        json_schema_extra={
            "options": {
                "private_covered": "Private, covered by the Act",
                "private_not_covered": "Private, not covered",
                "government": "Central government",
            }
        },
    )


def gratuity(i: GratuityInput) -> CalcResult:
    wage = i.monthly_basic_da
    if i.years_of_service < 5:
        return CalcResult(
            metrics=[metric("gratuity", "Gratuity payable", ZERO, emphasis=True)],
            notes=["Gratuity needs 5 years of continuous service, except on death or disablement."],
        )
    if i.employer_type == "government":
        # Central government: a quarter of a month's pay per completed half-year, up to 16.5 months.
        half_years = i.years_of_service * 2 + i.extra_months // 6
        amount = min(wage * half_years / 4, wage * Decimal("16.5"), GRATUITY_CEILING["government"])
        exempt = amount
    elif i.employer_type == "private_covered":
        # 15 days' wages per year (a month counted as 26 days); a part year over 6 months counts as a year.
        counted = i.years_of_service + (1 if i.extra_months > 6 else 0)
        amount = min(wage * 15 / 26 * counted, GRATUITY_CEILING["private_covered"])
        exempt = min(amount, GRATUITY_TAX_EXEMPT_PRIVATE)
    else:
        # Not covered by the Act: half a month's pay per completed year (a month counted as 30 days).
        amount = wage * 15 / 30 * i.years_of_service
        exempt = min(amount, GRATUITY_TAX_EXEMPT_PRIVATE)
    return CalcResult(
        metrics=[
            metric("gratuity", "Gratuity payable", amount, emphasis=True),
            metric("tax_exempt", "Tax-free", exempt),
            metric("taxable", "Taxable", amount - exempt),
        ],
        notes=[
            "Ceilings: ₹20 lakh under the Payment of Gratuity Act, ₹25 lakh for central government staff.",
            "For private-sector employees the ₹20 lakh tax exemption is a lifetime limit across employers.",
        ],
    )


# ---- Savings goal ----------------------------------------------------------------------------

MAX_GOAL_MONTHS = 1200


class SavingsGoalInput(CalcInput):
    target_amount: Rupees = Field(Decimal(500_000), title="Target amount", gt=0)
    current_savings: Rupees = Field(Decimal(50_000), title="Saved so far")
    monthly_contribution: Rupees = Field(Decimal(10_000), title="Monthly saving")
    annual_return_pct: Rate = Field(Decimal(6), title="Expected annual return")
    target_months: int = Field(
        0,
        title="Reach it within (optional)",
        ge=0,
        le=720,
        json_schema_extra={"unit": "months"},
        description="Leave at 0 to skip.",
    )


def savings_goal(i: SavingsGoalInput) -> CalcResult:
    r = monthly(i.annual_return_pct)
    value, months = i.current_savings, 0
    while value < i.target_amount and months < MAX_GOAL_MONTHS:
        value = (value + i.monthly_contribution) * (1 + r)
        months += 1
    reached = value >= i.target_amount
    metrics = [
        metric(
            "months_to_goal",
            "Months to reach the goal",
            months if reached else "Not reachable",
            "months" if reached else "text",
            emphasis=True,
        ),
    ]
    if i.target_months:
        gap = i.target_amount - i.current_savings * (1 + r) ** i.target_months
        metrics.append(
            metric(
                "required_monthly",
                f"Monthly saving to reach it in {i.target_months} months",
                max(ZERO, payment_for_fv(gap, r, i.target_months)),
            )
        )
    return CalcResult(
        metrics=metrics,
        notes=[] if reached else ["At this saving rate the goal is more than 100 years away."],
    )
