"""Old vs new regime, what would lower the bill, and the advance tax calendar.

Every saving here comes from re-running `compute` with the change applied, never from a rule of
thumb like "30% of the gap": rebates, slab edges and surcharge relief all make the real figure differ.
"""

from dataclasses import dataclass
from datetime import date
from decimal import ROUND_CEILING, Decimal
from typing import Literal

from app.modules.tax_planner.domain.inputs import TaxInputs
from app.modules.tax_planner.domain.rules import AgeGroup, Regime, TaxYear
from app.modules.tax_planner.domain.tax import ZERO, RegimeResult, compute, rupees

MIN_WORTHWHILE = Decimal(500)  # savings below this aren't worth a recommendation
BREAK_EVEN_STEP = Decimal(1_000)


@dataclass(frozen=True, slots=True)
class Comparison:
    new: RegimeResult
    old: RegimeResult
    better: Regime | None  # None when both come to the same tax
    difference: Decimal
    break_even_deductions: Decimal | None  # more old-regime deductions needed to match the new one

    def of(self, regime: Regime) -> RegimeResult:
        return self.new if regime is Regime.NEW else self.old

    @property
    def lowest(self) -> Decimal:
        return min(self.new.total_tax, self.old.total_tax)


def _break_even(i: TaxInputs, year: TaxYear, target: Decimal, current: Decimal) -> Decimal | None:
    """Smallest extra deduction (to ₹1,000) that brings the old regime down to `target`."""
    if current <= target:
        return None

    def old_with(extra: Decimal) -> Decimal:
        return compute(
            i.model_copy(update={"other_deductions": i.other_deductions + extra}), year, Regime.OLD
        ).total_tax

    # Deductions can't go below zero slab income, so the whole of it is the most that could help.
    hi = compute(i, year, Regime.OLD).gross_total_income
    if old_with(hi) > target:
        return None
    lo = ZERO
    while hi - lo > BREAK_EVEN_STEP:
        mid = rupees((lo + hi) / 2)
        if old_with(mid) <= target:
            hi = mid
        else:
            lo = mid
    return (hi / BREAK_EVEN_STEP).to_integral_value(ROUND_CEILING) * BREAK_EVEN_STEP


def compare(i: TaxInputs, year: TaxYear) -> Comparison:
    new, old = compute(i, year, Regime.NEW), compute(i, year, Regime.OLD)
    diff = abs(new.total_tax - old.total_tax)
    better = None if diff == 0 else Regime.NEW if new.total_tax < old.total_tax else Regime.OLD
    return Comparison(
        new=new,
        old=old,
        better=better,
        difference=diff,
        break_even_deductions=_break_even(i, year, new.total_tax, old.total_tax),
    )


# ---- Recommendations ------------------------------------------------------------------------

Kind = Literal["regime", "deduction", "timing"]


@dataclass(frozen=True, slots=True)
class Recommendation:
    key: str
    kind: Kind
    title: str
    detail: str
    saving: Decimal  # tax saved this year (or later, for timing ideas)
    amount: Decimal | None = None  # how much to invest, claim or realise to get it


def _saving_from(i: TaxInputs, year: TaxYear, now: Decimal, **update: Decimal) -> Decimal:
    """Tax saved, in whichever regime ends up cheaper, if the inputs changed by `update`."""
    changed = i.model_copy(update=update)
    after = min(compute(changed, year, Regime.NEW).total_tax, compute(changed, year, Regime.OLD).total_tax)
    return max(ZERO, now - after)


def recommendations(i: TaxInputs, year: TaxYear, c: Comparison, chosen: Regime) -> list[Recommendation]:
    recs: list[Recommendation] = []
    chosen_tax = c.of(chosen).total_tax
    if c.better and c.better is not chosen:
        detail = (
            "Tell your employer at the start of the year so less tax is deducted, or pick it when you file."
            if not i.business_income
            else "With business income you can leave the new regime only once, so weigh future years too."
        )
        recs.append(
            Recommendation(
                "switch_regime",
                "regime",
                f"File under the {c.better.value} regime",
                detail,
                chosen_tax - c.lowest,
            )
        )

    senior = i.age_group is not AgeGroup.UNDER_60
    gaps: list[tuple[str, str, str, str, Decimal]] = [
        (
            "80c",
            "sec_80c",
            "Use the rest of your 80C limit",
            "ELSS funds, PPF, voluntary EPF, life cover premiums, children's tuition and home loan "
            "principal all count.",
            year.limit_80c - i.sec_80c,
        ),
        (
            "80ccd_1b",
            "sec_80ccd_1b",
            "Add to NPS for the extra ₹50,000 deduction",
            "Section 80CCD(1B) is over and above 80C. The money is locked in until you turn 60.",
            year.limit_80ccd_1b - i.sec_80ccd_1b,
        ),
        (
            "80d_self",
            "health_premium_self",
            "Get or top up health insurance",
            "Premiums for you, your spouse and children are deductible, and the cover protects your "
            "savings from a hospital bill.",
            (year.limit_80d_senior if senior else year.limit_80d) - i.health_premium_self,
        ),
        (
            "80d_parents",
            "health_premium_parents",
            "Insure your parents",
            "Their health insurance premiums get a separate 80D limit, higher if they're 60 or over.",
            (year.limit_80d_senior if i.parents_senior else year.limit_80d) - i.health_premium_parents,
        ),
    ]
    if i.basic_salary:
        employer_cap = rupees(i.basic_salary * year.new.employer_nps_pct)
        gaps.append(
            (
                "employer_nps",
                "employer_nps",
                "Ask your employer to pay part of your salary into NPS",
                "Employer NPS contributions up to 14% of basic pay are deductible in the new regime too. "
                "Your take-home pay drops by the same amount.",
                min(employer_cap, i.salary) - i.employer_nps,
            )
        )
    for key, fld, title, detail, gap in gaps:
        if gap <= 0:
            continue
        saving = _saving_from(i, year, c.lowest, **{fld: getattr(i, fld) + gap})
        if saving >= MIN_WORTHWHILE:
            recs.append(Recommendation(key, "deduction", title, detail, saving, gap))

    unused = year.ltcg_equity_exemption - i.ltcg_equity
    if (i.ltcg_equity or i.stcg_equity) and unused > 0:
        recs.append(
            Recommendation(
                "harvest_ltcg",
                "timing",
                "Book long-term equity gains tax-free",
                "Selling and buying back equity held over a year resets its cost, so the first ₹1.25 lakh of "
                "gains each year is never taxed. The saving shows up when you finally sell.",
                rupees(unused * year.ltcg_rate * (1 + year.cess)),
                unused,
            )
        )
    return sorted(recs, key=lambda r: r.saving, reverse=True)


# ---- Advance tax ----------------------------------------------------------------------------

InstalmentStatus = Literal["paid", "short", "next", "upcoming"]
AdvanceReason = Literal["required", "below_threshold", "senior_exempt"]


@dataclass(frozen=True, slots=True)
class Instalment:
    due: date
    cumulative_pct: Decimal
    cumulative_amount: Decimal
    status: InstalmentStatus


@dataclass(frozen=True, slots=True)
class AdvanceTax:
    reason: AdvanceReason
    liability: Decimal  # tax for the year less TDS
    paid: Decimal
    balance: Decimal
    instalments: list[Instalment]

    @property
    def required(self) -> bool:
        return self.reason == "required"


def advance_tax(i: TaxInputs, year: TaxYear, total_tax: Decimal, today: date) -> AdvanceTax:
    liability = max(ZERO, total_tax - i.tds)
    balance = max(ZERO, liability - i.advance_tax_paid)
    if liability < year.advance_tax_threshold:
        reason: AdvanceReason = "below_threshold"
    elif i.resident and i.age_group is not AgeGroup.UNDER_60 and not i.business_income:
        reason = "senior_exempt"
    else:
        reason = "required"
    if reason != "required":
        return AdvanceTax(reason, liability, i.advance_tax_paid, balance, [])

    # Presumptive business income (44AD/44ADA) pays it all by 15 March.
    schedule = year.advance_tax_instalments[-1:] if i.presumptive_business else year.advance_tax_instalments
    instalments: list[Instalment] = []
    next_marked = False
    for due, share in schedule:
        amount = rupees(liability * share)
        if due < today:
            status: InstalmentStatus = "paid" if i.advance_tax_paid >= amount else "short"
        elif not next_marked:
            status, next_marked = "next", True
        else:
            status = "upcoming"
        instalments.append(Instalment(due, share * 100, amount, status))
    return AdvanceTax(reason, liability, i.advance_tax_paid, balance, instalments)
