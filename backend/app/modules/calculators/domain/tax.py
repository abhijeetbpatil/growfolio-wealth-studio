"""Tax calculators. The rules and maths come from the tax planner's domain so both always agree."""

from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import Field

from app.modules.calculators.domain.core import (
    ZERO,
    CalcInput,
    CalcResult,
    Months,
    Rate,
    Rupees,
    metric,
    pct,
    table,
)
from app.modules.tax_planner.domain.advice import compare
from app.modules.tax_planner.domain.inputs import TaxInputs
from app.modules.tax_planner.domain.rules import AgeGroup, TaxYear, current_year
from app.modules.tax_planner.domain.tax import hra_exemption


def _year() -> TaxYear:
    return current_year(date.today())


# ---- HRA ------------------------------------------------------------------------------------


class HraInput(CalcInput):
    basic_monthly: Rupees = Field(Decimal(50_000), title="Basic pay plus DA, a month")
    hra_monthly: Rupees = Field(Decimal(20_000), title="HRA received, a month")
    rent_monthly: Rupees = Field(Decimal(25_000), title="Rent paid, a month")
    metro: bool = Field(
        True,
        title="Renting in a 50% HRA city",
        description="Delhi, Mumbai, Kolkata and Chennai; from FY 2026-27 also Bengaluru, Hyderabad, Pune "
        "and Ahmedabad.",
    )
    tax_slab_pct: Rate = Field(Decimal(30), title="Your tax slab")


_LIMITED_BY = {
    "received": "the HRA you receive",
    "rent": "rent paid over 10% of basic",
    "basic_share": "the share of basic pay allowed for your city",
}


def hra(i: HraInput) -> CalcResult:
    h = hra_exemption(i.basic_monthly * 12, i.hra_monthly * 12, i.rent_monthly * 12, i.metro)
    saving = h.exempt * pct(i.tax_slab_pct) * (1 + _year().cess)
    share = "50%" if i.metro else "40%"
    return CalcResult(
        metrics=[
            metric("exempt", "Tax-free HRA a year", h.exempt, emphasis=True),
            metric("taxable", "Taxable HRA a year", h.taxable),
            metric("saving", "Tax saved a year", saving),
            metric("limited_by", "Limited by", _LIMITED_BY[h.limited_by], "text"),
        ],
        tables=[
            table(
                "limits",
                "The exemption is the lowest of these",
                [("rule", "Rule", "text"), ("amount", "Yearly amount", "inr")],
                [
                    {"rule": "HRA received", "amount": h.received},
                    {"rule": "Rent paid minus 10% of basic", "amount": h.rent_over_tenth_of_basic},
                    {"rule": f"{share} of basic", "amount": h.share_of_basic},
                ],
                chart="bar",
            )
        ],
        notes=[
            "HRA is tax-free only in the old regime. In the new regime all of it is taxed.",
            "Keep rent receipts. If you pay over ₹1 lakh a year, your employer needs your landlord's PAN.",
        ],
    )


# ---- Capital gains --------------------------------------------------------------------------

Asset = Literal["listed_equity", "listed_other", "debt_fund", "property", "other"]
# Months held after which a gain is long-term (sales from 23 July 2024). None: always short-term.
_LONG_TERM_AFTER: dict[str, int | None] = {
    "listed_equity": 12,
    "listed_other": 12,
    "debt_fund": None,
    "property": 24,
    "other": 24,
}


class CapitalGainsInput(CalcInput):
    asset: Asset = Field(
        "listed_equity",
        title="What you sold",
        json_schema_extra={
            "options": {
                "listed_equity": "Listed shares or equity funds",
                "listed_other": "Gold ETFs, listed bonds or REITs",
                "debt_fund": "Debt funds bought from April 2023",
                "property": "Property",
                "other": "Gold, unlisted shares or anything else",
            }
        },
    )
    purchase_value: Rupees = Field(Decimal(500_000), title="What you paid", gt=0)
    sale_value: Rupees = Field(Decimal(800_000), title="What you sold it for")
    costs: Rupees = Field(
        Decimal(0), title="Costs", description="Brokerage, stamp duty, improvements and other selling costs"
    )
    months_held: Months = Field(18, title="Time held")
    tax_slab_pct: Rate = Field(Decimal(30), title="Your tax slab")
    exemption_used: Rupees = Field(
        Decimal(0),
        title="Long-term equity gains already booked this year",
        description="The first ₹1.25 lakh of these each year is tax-free.",
    )


def capital_gains(i: CapitalGainsInput) -> CalcResult:
    y = _year()
    gain = i.sale_value - i.purchase_value - i.costs
    after = _LONG_TERM_AFTER[i.asset]
    long_term = after is not None and i.months_held > after
    exempt = ZERO
    if gain <= 0:
        rate, rate_label = ZERO, "No tax on a loss"
    elif i.asset == "listed_equity" and long_term:
        exempt = min(gain, max(ZERO, y.ltcg_equity_exemption - i.exemption_used))
        rate, rate_label = y.ltcg_rate, "12.5% above ₹1.25 lakh"
    elif long_term:
        rate, rate_label = y.ltcg_rate, "12.5%"
    elif i.asset == "listed_equity":
        rate, rate_label = y.stcg_equity_rate, "20%"
    else:
        rate, rate_label = pct(i.tax_slab_pct), "Your slab rate"
    taxable = max(ZERO, gain - exempt)
    tax = taxable * rate * (1 + y.cess)

    notes = ["Includes 4% cess but not surcharge, which applies only above ₹50 lakh of income."]
    if gain < 0:
        notes.append("A loss can be set off against other capital gains and carried forward for 8 years.")
    elif not long_term and after is not None:
        notes.append(f"Held for over {after} months, this gain would be long-term and taxed at 12.5%.")
    if i.asset == "debt_fund":
        notes.append(
            "Debt funds bought from 1 April 2023 are taxed at your slab rate however long you hold them."
        )
    if i.asset == "property" and long_term:
        notes.append(
            "For property bought before 23 July 2024 you can instead pay 20% with indexation; "
            "use whichever is lower. Sections 54 and 54EC can exempt the gain if you reinvest it."
        )
    return CalcResult(
        metrics=[
            metric("gain", "Capital gain", gain),
            metric("term", "Type of gain", "Long-term" if long_term else "Short-term", "text"),
            metric("rate", "Tax rate", rate_label, "text"),
            metric("tax", "Tax payable", tax, emphasis=True),
            metric("net", "You keep after costs and tax", i.sale_value - i.costs - tax),
        ],
        notes=notes,
    )


# ---- Old vs new regime ----------------------------------------------------------------------


class TaxSavingInput(CalcInput):
    age_group: Literal["under_60", "senior", "super_senior"] = Field(
        "under_60",
        title="Your age",
        json_schema_extra={
            "options": {"under_60": "Under 60", "senior": "60 to 79", "super_senior": "80 or over"}
        },
    )
    salary: Rupees = Field(Decimal(1_800_000), title="Yearly salary before tax")
    other_income: Rupees = Field(
        Decimal(0), title="Other income", description="Interest, rent, freelance work"
    )
    sec_80c: Rupees = Field(
        Decimal(150_000), title="80C investments", description="EPF, PPF, ELSS, life cover"
    )
    sec_80ccd_1b: Rupees = Field(Decimal(0), title="Your own NPS contribution")
    health_premium: Rupees = Field(Decimal(25_000), title="Health insurance premiums")
    home_loan_interest: Rupees = Field(
        Decimal(0), title="Home loan interest", description="On the home you live in"
    )
    hra_exemption: Rupees = Field(
        Decimal(0), title="Tax-free HRA", description="Work it out with the HRA calculator"
    )


def tax_saving(i: TaxSavingInput) -> CalcResult:
    y = _year()
    c = compare(
        TaxInputs(
            age_group=AgeGroup(i.age_group),
            salary=i.salary,
            other_income=i.other_income,
            sec_80c=i.sec_80c,
            sec_80ccd_1b=i.sec_80ccd_1b,
            health_premium_self=i.health_premium,
            self_occupied_interest=i.home_loan_interest,
            # HRA only lowers old-regime income, exactly like an old-regime-only deduction.
            other_deductions=i.hra_exemption,
        ),
        y,
    )
    better = {None: "Either, they're equal", "new": "New regime", "old": "Old regime"}[c.better]
    rows = [
        {"item": "Taxable income", "new": c.new.total_income, "old": c.old.total_income},
        {
            "item": "Deductions",
            "new": sum((d.amount for d in c.new.deductions), ZERO),
            "old": sum((d.amount for d in c.old.deductions), ZERO),
        },
        {"item": "Tax", "new": c.new.total_tax, "old": c.old.total_tax},
    ]
    metrics = [
        metric("new_tax", "Tax in the new regime", c.new.total_tax),
        metric("old_tax", "Tax in the old regime", c.old.total_tax),
        metric("better", "Lower tax", better, "text", emphasis=True),
        metric("difference", "You save", c.difference),
    ]
    if c.break_even_deductions:
        metrics.append(
            metric("break_even", "More deductions the old regime needs to match", c.break_even_deductions)
        )
    return CalcResult(
        metrics=metrics,
        tables=[
            table(
                "regimes",
                "Side by side",
                [("item", "Item", "text"), ("new", "New regime", "inr"), ("old", "Old regime", "inr")],
                rows,
            )
        ],
        notes=[
            f"Rules for {y.label}, including 4% cess and each regime's standard deduction on salary.",
            "For HRA, capital gains, business income and advance tax, use the tax planner.",
        ],
    )
