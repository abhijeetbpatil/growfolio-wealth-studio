"""Market-linked investing: SIP, lump sum, CAGR, goals, simulators and product comparisons."""

from decimal import Decimal
from typing import Literal, Self

from pydantic import Field, model_validator

from app.modules.calculators.domain.core import (
    ONE,
    ZERO,
    Age,
    CalcInput,
    CalcResult,
    CalculationError,
    Kind,
    Rate,
    Rupees,
    Years,
    fv_annuity_due,
    metric,
    monthly,
    payment_for_fv,
    pct,
    table,
)

_GROWTH_COLS: list[tuple[str, str, Kind]] = [
    ("year", "Year", "years"),
    ("invested", "Invested", "inr"),
    ("value", "Value", "inr"),
]

# Equity LTCG after 23 July 2024: 12.5% above ₹1.25 lakh of gains per financial year.
LTCG_RATE = Decimal("0.125")
LTCG_EXEMPTION = Decimal(125_000)


def _equity_ltcg(gain: Decimal) -> Decimal:
    return max(ZERO, gain - LTCG_EXEMPTION) * LTCG_RATE


def _grow_monthly(
    years: int,
    rate_pct: Decimal,
    monthly_amount: Decimal,
    step_up_pct: Decimal = ZERO,
    lumpsum: Decimal = ZERO,
) -> list[dict[str, Decimal | int]]:
    """Month-by-month growth of a lump sum plus start-of-month contributions stepped up yearly."""
    r = monthly(rate_pct)
    value, invested, payment = lumpsum, lumpsum, monthly_amount
    rows: list[dict[str, Decimal | int]] = []
    for year in range(1, years + 1):
        for _ in range(12):
            value = (value + payment) * (1 + r)
            invested += payment
        rows.append({"year": year, "invested": invested, "value": value})
        payment *= 1 + pct(step_up_pct)
    return rows


# ---- SIP -------------------------------------------------------------------------------------


class SipInput(CalcInput):
    monthly_investment: Rupees = Field(Decimal(10_000), title="Monthly investment", gt=0)
    annual_return_pct: Rate = Field(Decimal(12), title="Expected annual return")
    years: Years = Field(10, title="Investment period")
    annual_step_up_pct: Rate = Field(
        Decimal(0), title="Yearly step-up", description="Raise the SIP by this much each year."
    )


def sip(i: SipInput) -> CalcResult:
    rows = _grow_monthly(i.years, i.annual_return_pct, i.monthly_investment, i.annual_step_up_pct)
    end = rows[-1]
    return CalcResult(
        metrics=[
            metric("invested", "Total invested", end["invested"]),
            metric("gains", "Estimated gains", Decimal(end["value"]) - Decimal(end["invested"])),
            metric("maturity_value", "Maturity value", end["value"], emphasis=True),
        ],
        tables=[table("growth", "Year by year", _GROWTH_COLS, rows, chart="area")],
        notes=["Assumes a constant return and contributions at the start of each month. Real returns vary."],
    )


# ---- Lump sum --------------------------------------------------------------------------------


class LumpsumInput(CalcInput):
    amount: Rupees = Field(Decimal(100_000), title="Investment amount", gt=0)
    annual_return_pct: Rate = Field(Decimal(12), title="Expected annual return")
    years: Years = Field(10, title="Investment period")


def lumpsum(i: LumpsumInput) -> CalcResult:
    rows = [
        {"year": y, "invested": i.amount, "value": i.amount * (1 + pct(i.annual_return_pct)) ** y}
        for y in range(1, i.years + 1)
    ]
    value = i.amount * (1 + pct(i.annual_return_pct)) ** i.years
    return CalcResult(
        metrics=[
            metric("invested", "Amount invested", i.amount),
            metric("gains", "Estimated gains", value - i.amount),
            metric("maturity_value", "Maturity value", value, emphasis=True),
        ],
        tables=[table("growth", "Year by year", _GROWTH_COLS, rows, chart="area")],
        notes=["Compounded once a year at a constant return."],
    )


# ---- CAGR ------------------------------------------------------------------------------------


class CagrInput(CalcInput):
    initial_value: Rupees = Field(Decimal(100_000), title="Initial value", gt=0)
    final_value: Rupees = Field(Decimal(200_000), title="Final value")
    years: Decimal = Field(
        Decimal(5),
        title="Holding period",
        gt=0,
        le=100,
        decimal_places=2,
        json_schema_extra={"unit": "years"},
    )


def cagr(i: CagrInput) -> CalcResult:
    growth = i.final_value / i.initial_value
    rate = growth ** (ONE / i.years) - 1 if growth > 0 else -ONE
    return CalcResult(
        metrics=[
            metric("cagr_pct", "CAGR", rate * 100, "pct", emphasis=True),
            metric("absolute_return_pct", "Absolute return", (growth - 1) * 100, "pct"),
            metric("gain", "Gain", i.final_value - i.initial_value),
        ],
        notes=["CAGR is the steady yearly rate that turns the initial value into the final value."],
    )


# ---- Goal planning (shared by goal SIP and children's education) -----------------------------


def _goal_plan(
    cost_today: Decimal, years: int, inflation_pct: Decimal, return_pct: Decimal, savings: Decimal
) -> CalcResult:
    r, n = monthly(return_pct), years * 12
    future_cost = cost_today * (1 + pct(inflation_pct)) ** years
    savings_fv = savings * (1 + r) ** n
    shortfall = max(ZERO, future_cost - savings_fv)
    monthly_sip = payment_for_fv(shortfall, r, n)
    rows = [
        {
            "year": y,
            "goal_cost": cost_today * (1 + pct(inflation_pct)) ** y,
            "value": savings * (1 + r) ** (12 * y) + fv_annuity_due(monthly_sip, r, 12 * y),
        }
        for y in range(1, years + 1)
    ]
    return CalcResult(
        metrics=[
            metric("future_cost", "Goal cost when due", future_cost),
            metric("savings_future_value", "Current savings will grow to", savings_fv),
            metric("monthly_sip", "Monthly SIP needed", monthly_sip, emphasis=True),
            metric("lumpsum_today", "Or invest today", shortfall / (1 + r) ** n),
        ],
        tables=[
            table(
                "progress",
                "Savings against goal cost",
                [("year", "Year", "years"), ("goal_cost", "Goal cost", "inr"), ("value", "Savings", "inr")],
                rows,
                chart="area",
            )
        ],
        notes=[] if shortfall else ["Your current savings already cover this goal at the assumed return."],
    )


class GoalInput(CalcInput):
    goal_amount: Rupees = Field(Decimal(2_500_000), title="Goal cost today", gt=0)
    years: Years = Field(8, title="Years to goal")
    inflation_pct: Rate = Field(Decimal(6), title="Inflation")
    annual_return_pct: Rate = Field(Decimal(12), title="Expected annual return")
    current_savings: Rupees = Field(Decimal(0), title="Savings already set aside")


def goal(i: GoalInput) -> CalcResult:
    return _goal_plan(i.goal_amount, i.years, i.inflation_pct, i.annual_return_pct, i.current_savings)


class ChildEducationInput(CalcInput):
    child_age: Age = Field(5, title="Child's age", le=25)
    course_start_age: Age = Field(18, title="Age when the course starts", ge=1, le=30)
    course_cost_today: Rupees = Field(Decimal(2_000_000), title="Course cost today", gt=0)
    education_inflation_pct: Rate = Field(Decimal(10), title="Education cost inflation")
    annual_return_pct: Rate = Field(Decimal(12), title="Expected annual return")
    current_savings: Rupees = Field(Decimal(0), title="Savings already set aside")

    @model_validator(mode="after")
    def _start_after_now(self) -> Self:
        if self.course_start_age <= self.child_age:
            raise ValueError("Course start age must be after the child's current age")
        return self


def child_education(i: ChildEducationInput) -> CalcResult:
    return _goal_plan(
        i.course_cost_today,
        i.course_start_age - i.child_age,
        i.education_inflation_pct,
        i.annual_return_pct,
        i.current_savings,
    )


# ---- Compound interest -----------------------------------------------------------------------

_FREQUENCY = {"yearly": 1, "half-yearly": 2, "quarterly": 4, "monthly": 12, "daily": 365}


class CompoundInterestInput(CalcInput):
    principal: Rupees = Field(Decimal(100_000), title="Principal", gt=0)
    annual_rate_pct: Rate = Field(Decimal(8), title="Annual interest rate")
    years: Years = Field(10, title="Period")
    compounding: Literal["yearly", "half-yearly", "quarterly", "monthly", "daily"] = Field(
        "quarterly", title="Compounding"
    )


def compound_interest(i: CompoundInterestInput) -> CalcResult:
    k = _FREQUENCY[i.compounding]
    per = pct(i.annual_rate_pct) / k
    rows = [
        {"year": y, "invested": i.principal, "value": i.principal * (1 + per) ** (k * y)}
        for y in range(1, i.years + 1)
    ]
    value = i.principal * (1 + per) ** (k * i.years)
    return CalcResult(
        metrics=[
            metric("interest", "Interest earned", value - i.principal),
            metric("effective_annual_rate_pct", "Effective annual rate", ((1 + per) ** k - 1) * 100, "pct"),
            metric("maturity_value", "Maturity value", value, emphasis=True),
        ],
        tables=[table("growth", "Year by year", _GROWTH_COLS, rows, chart="area")],
    )


# ---- Investment simulator --------------------------------------------------------------------


class SimulatorInput(CalcInput):
    mode: Literal["sip", "lumpsum", "hybrid"] = Field("hybrid", title="Investment style")
    lumpsum_amount: Rupees = Field(Decimal(100_000), title="Lump sum")
    monthly_investment: Rupees = Field(Decimal(10_000), title="Monthly investment")
    annual_step_up_pct: Rate = Field(Decimal(5), title="Yearly step-up")
    annual_return_pct: Rate = Field(Decimal(12), title="Expected annual return")
    years: Years = Field(15, title="Period")
    inflation_pct: Rate = Field(Decimal(6), title="Inflation")

    @model_validator(mode="after")
    def _has_money(self) -> Self:
        if self.mode != "sip" and self.lumpsum_amount <= 0:
            raise ValueError("Enter a lump sum amount")
        if self.mode != "lumpsum" and self.monthly_investment <= 0:
            raise ValueError("Enter a monthly investment")
        return self


def investment_simulator(i: SimulatorInput) -> CalcResult:
    rows = _grow_monthly(
        i.years,
        i.annual_return_pct,
        i.monthly_investment if i.mode != "lumpsum" else ZERO,
        i.annual_step_up_pct,
        lumpsum=i.lumpsum_amount if i.mode != "sip" else ZERO,
    )
    deflator = 1 + pct(i.inflation_pct)
    for r in rows:
        r["real_value"] = Decimal(r["value"]) / deflator ** int(r["year"])
    end = rows[-1]
    return CalcResult(
        metrics=[
            metric("invested", "Total invested", end["invested"]),
            metric("gains", "Estimated gains", Decimal(end["value"]) - Decimal(end["invested"])),
            metric("maturity_value", "Value at the end", end["value"], emphasis=True),
            metric("real_value", "In today's money", end["real_value"]),
        ],
        tables=[
            table(
                "growth",
                "Year by year",
                [*_GROWTH_COLS, ("real_value", "In today's money", "inr")],
                rows,
                chart="area",
            )
        ],
        notes=["Monthly contributions are made at the start of each month; the lump sum compounds monthly."],
    )


# ---- ULIP vs mutual fund ---------------------------------------------------------------------

ULIP_TAX_FREE_PREMIUM = Decimal(250_000)


class UlipVsMfInput(CalcInput):
    annual_investment: Rupees = Field(Decimal(100_000), title="Yearly investment", gt=0)
    years: Years = Field(15, title="Period", ge=5, le=40)
    annual_return_pct: Rate = Field(Decimal(12), title="Expected gross return")
    ulip_allocation_charge_pct: Rate = Field(Decimal(5), title="ULIP premium allocation charge (first year)")
    ulip_admin_charge_monthly: Rupees = Field(
        Decimal(500), title="ULIP policy admin charge per month", le=10_000
    )
    ulip_fund_management_pct: Rate = Field(Decimal("1.35"), title="ULIP fund management charge", le=5)
    mf_expense_ratio_pct: Rate = Field(Decimal(1), title="Mutual fund expense ratio", le=5)


def ulip_vs_mf(i: UlipVsMfInput) -> CalcResult:
    ulip_growth = 1 + pct(i.annual_return_pct - i.ulip_fund_management_pct)
    mf_growth = 1 + pct(i.annual_return_pct - i.mf_expense_ratio_pct)
    ulip = mf = invested = ZERO
    rows: list[dict[str, Decimal | int | str]] = []
    for y in range(1, i.years + 1):
        allocation = pct(i.ulip_allocation_charge_pct) if y == 1 else ZERO
        ulip = (
            ulip + i.annual_investment * (1 - allocation) - i.ulip_admin_charge_monthly * 12
        ) * ulip_growth
        mf = (mf + i.annual_investment) * mf_growth
        invested += i.annual_investment
        rows.append({"year": y, "invested": invested, "ulip": ulip, "mf": mf})
    if ulip <= 0:
        raise CalculationError("ULIP charges exceed the premium, so the fund never grows")

    # Sec 10(10D): ULIP maturity is exempt only while yearly premiums stay within ₹2.5 lakh.
    ulip_tax = ZERO if i.annual_investment <= ULIP_TAX_FREE_PREMIUM else _equity_ltcg(ulip - invested)
    mf_tax = _equity_ltcg(mf - invested)
    ulip_net, mf_net = ulip - ulip_tax, mf - mf_tax
    return CalcResult(
        metrics=[
            metric("invested", "Total invested", invested),
            metric("ulip_after_tax", "ULIP value after tax", ulip_net),
            metric("mf_after_tax", "Mutual fund value after tax", mf_net),
            metric(
                "difference",
                "Mutual fund ahead by" if mf_net >= ulip_net else "ULIP ahead by",
                abs(mf_net - ulip_net),
                emphasis=True,
            ),
        ],
        tables=[
            table(
                "growth",
                "Value before tax",
                [
                    ("year", "Year", "years"),
                    ("invested", "Invested", "inr"),
                    ("ulip", "ULIP", "inr"),
                    ("mf", "Mutual fund", "inr"),
                ],
                rows,
                chart="area",
            )
        ],
        notes=[
            "ULIP figures leave out mortality charges for the life cover, so the real ULIP value is lower.",
            "Mutual fund tax assumes equity LTCG at 12.5% above ₹1.25 lakh, redeemed in one financial year.",
            "ULIP maturity is tax-free under section 10(10D) only if yearly premiums stay within ₹2.5 lakh "
            "and the sum assured is at least 10 times the premium.",
        ],
    )


# ---- Gold ------------------------------------------------------------------------------------

GOLD_GST = Decimal("0.03")
SGB_INTEREST = Decimal("0.025")


class GoldInput(CalcInput):
    amount: Rupees = Field(Decimal(100_000), title="Amount to invest", gt=0)
    years: Years = Field(8, title="Holding period", le=30)
    gold_price_growth_pct: Rate = Field(Decimal(10), title="Expected gold price growth")
    making_charges_pct: Rate = Field(Decimal(8), title="Jewellery making charges", le=30)
    etf_expense_ratio_pct: Rate = Field(Decimal("0.5"), title="Gold ETF expense ratio", le=3)
    tax_slab_pct: Rate = Field(Decimal(30), title="Your income tax slab", le=30)


def gold(i: GoldInput) -> CalcResult:
    growth = (1 + pct(i.gold_price_growth_pct)) ** i.years
    slab = pct(i.tax_slab_pct)

    def capital_gains_tax(gain: Decimal, long_term: bool) -> Decimal:
        return max(ZERO, gain) * (LTCG_RATE if long_term else slab)

    # Physical: GST is charged on gold plus making charges; neither is recovered on resale.
    metal = i.amount / ((1 + pct(i.making_charges_pct)) * (1 + GOLD_GST))
    physical = metal * growth
    physical_net = physical - capital_gains_tax(physical - i.amount, i.years > 2)

    etf = i.amount * ((1 + pct(i.gold_price_growth_pct)) * (1 - pct(i.etf_expense_ratio_pct))) ** i.years
    etf_net = etf - capital_gains_tax(etf - i.amount, i.years > 1)

    # SGB: 2.5% yearly interest taxed at slab; gains on RBI redemption (from year 5) are exempt.
    sgb = i.amount * growth
    sgb_interest = i.amount * SGB_INTEREST * i.years * (1 - slab)
    sgb_net = sgb + sgb_interest - (ZERO if i.years >= 5 else capital_gains_tax(sgb - i.amount, i.years > 1))

    options = [("Physical gold", physical_net), ("Gold ETF", etf_net), ("Sovereign gold bond", sgb_net)]
    best = max(options, key=lambda o: o[1])
    return CalcResult(
        metrics=[
            metric("physical_after_tax", "Physical gold after tax", physical_net),
            metric("etf_after_tax", "Gold ETF after tax", etf_net),
            metric("sgb_after_tax", "Sovereign gold bond after tax", sgb_net),
            metric("best", "Best option here", best[0], "text", emphasis=True),
        ],
        tables=[
            table(
                "compare",
                "After-tax value by form",
                [("form", "Form", "text"), ("value", "After tax", "inr"), ("gain", "Gain", "inr")],
                [{"form": name, "value": v, "gain": v - i.amount} for name, v in options],
                chart="bar",
            )
        ],
        notes=[
            "Tax uses rules for sales after 23 July 2024: 12.5% long-term gains with no indexation "
            "(physical gold after 24 months, ETFs after 12); shorter holdings are taxed at your slab.",
            "The government has not issued new sovereign gold bonds since February 2024; existing bonds "
            "trade on exchanges, where prices can differ from gold.",
        ],
    )
