"""Known-value checks for the calculators, plus the legacy bugs each rewrite fixes."""

from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.modules.calculators.application.registry import CATALOGUE, REGISTRY
from app.modules.calculators.domain import everyday, investing, loans, protection, retirement, savings, tax
from app.modules.calculators.domain.core import CalcResult, CalculationError, fv_annuity_due


def m(result: CalcResult, key: str) -> Decimal | str:
    return next(x.value for x in result.metrics if x.key == key)


def near(actual: object, expected: str, tol: str = "1") -> bool:
    return abs(Decimal(str(actual)) - Decimal(expected)) <= Decimal(tol)


@pytest.mark.parametrize("key", sorted(REGISTRY))
def test_every_calculator_runs_on_its_defaults(key: str) -> None:
    c = REGISTRY[key]
    result = c.run(c.inputs())
    assert result.metrics
    assert any(x.emphasis for x in result.metrics), "each result highlights one headline figure"
    result.model_dump_json()


def test_catalogue_covers_registry_with_defaults() -> None:
    assert [c.key for c in CATALOGUE] == list(REGISTRY)
    for info in CATALOGUE:
        names = {f.name for f in info.fields}
        assert names == set(info.defaults), info.key
        REGISTRY[info.key].inputs.model_validate(info.defaults)  # defaults round-trip through JSON


# ---- Investing -------------------------------------------------------------------------------


def test_sip_matches_published_amfi_style_value() -> None:
    # ₹10,000 a month at 12% for 20 years: ₹99,91,479 on standard SIP calculators.
    r = investing.sip(investing.SipInput(monthly_investment=10_000, annual_return_pct=12, years=20))
    assert near(m(r, "maturity_value"), "9991479")
    assert m(r, "invested") == Decimal(2_400_000)


def test_sip_step_up_beats_flat_and_zero_return_is_just_contributions() -> None:
    flat = investing.sip(investing.SipInput(years=10))
    stepped = investing.sip(investing.SipInput(years=10, annual_step_up_pct=10))
    assert Decimal(m(stepped, "maturity_value")) > Decimal(m(flat, "maturity_value"))
    zero = investing.sip(investing.SipInput(monthly_investment=1000, annual_return_pct=0, years=2))
    assert m(zero, "maturity_value") == m(zero, "invested") == Decimal(24_000)


def test_lumpsum_and_cagr_agree() -> None:
    r = investing.lumpsum(investing.LumpsumInput(amount=100_000, annual_return_pct=12, years=10))
    assert near(m(r, "maturity_value"), "310584.82", "0.01")
    c = investing.cagr(investing.CagrInput(initial_value=100_000, final_value=Decimal("310584.82"), years=10))
    assert near(m(c, "cagr_pct"), "12", "0.01")


def test_goal_sip_funds_the_inflated_goal() -> None:
    i = investing.GoalInput(goal_amount=1_000_000, years=10, inflation_pct=6, annual_return_pct=12)
    r = investing.goal(i)
    future = Decimal(1_000_000) * Decimal("1.06") ** 10
    grown = fv_annuity_due(Decimal(m(r, "monthly_sip")), Decimal("0.01"), 120)
    assert near(m(r, "future_cost"), str(future))
    assert near(grown, str(future), "100")  # within rounding of the SIP to paise


def test_goal_already_covered_needs_no_sip() -> None:
    r = investing.goal(investing.GoalInput(goal_amount=100_000, years=5, current_savings=1_000_000))
    assert m(r, "monthly_sip") == 0


def test_child_education_rejects_start_before_now() -> None:
    with pytest.raises(ValidationError):
        investing.ChildEducationInput(child_age=18, course_start_age=18)


def test_ulip_premium_above_limit_is_taxed() -> None:
    small = investing.ulip_vs_mf(investing.UlipVsMfInput(annual_investment=200_000))
    assert m(small, "ulip_after_tax") == small.tables[0].rows[-1]["ulip"]  # tax-free under 10(10D)
    big = investing.ulip_vs_mf(investing.UlipVsMfInput(annual_investment=300_000))
    assert Decimal(m(big, "ulip_after_tax")) < Decimal(big.tables[0].rows[-1]["ulip"])


def test_gold_uses_post_july_2024_tax() -> None:
    r = investing.gold(
        investing.GoldInput(amount=100_000, years=3, gold_price_growth_pct=10, etf_expense_ratio_pct=0)
    )
    # ETF held > 12 months: 12.5% on the gain, no indexation.
    gross = Decimal(100_000) * Decimal("1.1") ** 3
    assert near(m(r, "etf_after_tax"), str(gross - (gross - 100_000) * Decimal("0.125")))


# ---- Savings schemes -------------------------------------------------------------------------


def test_fd_quarterly_compounding() -> None:
    r = savings.fd(savings.FdInput(principal=100_000, annual_rate_pct=7, tenure_months=12))
    assert near(m(r, "maturity_value"), "107185.90", "0.01")


def test_rd_zero_rate_is_deposits() -> None:
    r = savings.rd(savings.RdInput(monthly_deposit=1000, annual_rate_pct=0, tenure_months=12))
    assert m(r, "maturity_value") == Decimal(12_000)


def test_ppf_maturity_and_80c_saving_capped_at_contribution() -> None:
    r = savings.ppf(
        savings.PpfInput(
            yearly_contribution=150_000,
            annual_rate_pct=Decimal("7.1"),
            years=15,
            current_balance=1_000_000,
            tax_slab_pct=30,
        )
    )
    # Legacy bug: 30% of the whole balance (opening balance included) with no cap.
    # Only the yearly contribution is deductible: 1.5L x 30% x 1.04 cess x 15 years.
    assert m(r, "tax_saved") == Decimal(702_000)
    plain = savings.ppf(
        savings.PpfInput(yearly_contribution=150_000, annual_rate_pct=Decimal("7.1"), years=15)
    )
    assert near(m(plain, "maturity_value"), "4068209")


def test_ppf_extension_blocks_of_five() -> None:
    savings.PpfInput(years=20)
    with pytest.raises(ValidationError):
        savings.PpfInput(years=17)


def test_epf_routes_8_33_pct_to_eps_up_to_wage_ceiling() -> None:
    base = {
        "monthly_basic_da": 50_000,
        "current_age": 30,
        "retirement_age": 31,
        "interest_rate_pct": 0,
        "annual_salary_increase_pct": 0,
    }
    r = savings.epf(savings.EpfInput(**base))
    assert m(r, "eps_contributions") == Decimal("14994")  # 15,000 x 8.33% x 12
    assert m(r, "employer_contributions") == Decimal("57006")  # 6,000 x 12 - EPS
    assert m(r, "maturity_value") == Decimal(72_000 + 57_006)
    non_member = savings.epf(savings.EpfInput(**base, eps_member=False))
    assert m(non_member, "employer_contributions") == Decimal(72_000)


def test_epf_interest_credited_yearly_on_monthly_balance() -> None:
    r = savings.epf(
        savings.EpfInput(
            monthly_basic_da=10_000,
            current_age=30,
            retirement_age=31,
            interest_rate_pct=12,
            annual_salary_increase_pct=0,
            eps_member=False,
        )
    )
    monthly = Decimal(2400)  # 12% + 12%
    expected_interest = sum(monthly * k for k in range(1, 13)) * Decimal("0.01")
    assert m(r, "interest") == expected_interest


def test_nps_tax_free_lumpsum_is_60_pct() -> None:
    forty = savings.nps(savings.NpsInput(annuity_pct=40))
    assert m(forty, "taxable_lumpsum") == 0
    twenty = savings.nps(savings.NpsInput(annuity_pct=20))
    assert near(m(twenty, "taxable_lumpsum"), str(Decimal(m(twenty, "corpus")) * Decimal("0.2")), "0.02")


@pytest.mark.parametrize(
    ("employer", "years", "months", "expected"),
    [
        ("private_covered", 4, 11, "0"),  # under 5 years
        ("private_covered", 10, 6, str(Decimal(50_000) * 15 / 26 * 10)),  # exactly 6 months: not rounded up
        ("private_covered", 10, 7, str(Decimal(50_000) * 15 / 26 * 11)),  # over 6 months counts as a year
        ("private_not_covered", 10, 11, str(Decimal(50_000) * 15 / 30 * 10)),
        ("government", 10, 6, str(Decimal(50_000) * 21 / 4)),  # 21 half-years x 1/4 month
    ],
)
def test_gratuity_rules(employer: str, years: int, months: int, expected: str) -> None:
    r = savings.gratuity(
        savings.GratuityInput(
            monthly_basic_da=50_000, years_of_service=years, extra_months=months, employer_type=employer
        )
    )  # type: ignore[arg-type]
    assert near(m(r, "gratuity"), expected, "0.01")


def test_gratuity_ceilings_and_exemption() -> None:
    private = savings.gratuity(savings.GratuityInput(monthly_basic_da=500_000, years_of_service=30))
    assert m(private, "gratuity") == Decimal(2_000_000)
    gov = savings.gratuity(
        savings.GratuityInput(monthly_basic_da=500_000, years_of_service=30, employer_type="government")
    )
    assert m(gov, "gratuity") == Decimal(2_500_000)
    assert m(gov, "taxable") == 0


def test_savings_goal_unreachable_and_required_monthly() -> None:
    never = savings.savings_goal(
        savings.SavingsGoalInput(
            target_amount=10**9, current_savings=0, monthly_contribution=1, annual_return_pct=0
        )
    )
    assert m(never, "months_to_goal") == "Not reachable"
    r = savings.savings_goal(
        savings.SavingsGoalInput(
            target_amount=120_000,
            current_savings=0,
            monthly_contribution=0,
            annual_return_pct=0,
            target_months=12,
        )
    )
    assert m(r, "required_monthly") == Decimal(10_000)


# ---- Retirement ------------------------------------------------------------------------------


def test_retirement_when_return_equals_inflation_has_no_divide_by_zero() -> None:
    # Legacy bug: corpus divided by (return - inflation).
    r = retirement.retirement(
        retirement.RetirementInput(
            current_age=59,
            retirement_age=60,
            life_expectancy=70,
            monthly_expenses=10_000,
            inflation_pct=6,
            post_retirement_return_pct=6,
            current_savings=0,
            monthly_investment=0,
        )
    )
    need = Decimal(10_000) * Decimal("1.06")
    assert near(m(r, "corpus_needed"), str(need * 120))


def test_retirement_shortfall_closed_by_extra_sip() -> None:
    r = retirement.retirement(retirement.RetirementInput())
    projection = next(t for t in r.tables if t.key == "projection")
    assert near(projection.rows[-1]["with_extra"], str(m(r, "corpus_needed")), "1000")


def test_retirement_age_order_validated() -> None:
    with pytest.raises(ValidationError):
        retirement.RetirementInput(current_age=60, retirement_age=55)


def test_pension_reduces_the_gap() -> None:
    none = retirement.pension_gap(retirement.PensionGapInput(expected_monthly_pension=0))
    some = retirement.pension_gap(retirement.PensionGapInput(expected_monthly_pension=30_000))
    assert Decimal(m(some, "corpus_needed")) < Decimal(m(none, "corpus_needed"))


def test_fire_number_and_years() -> None:
    r = retirement.fire(retirement.FireInput(annual_expenses=600_000, withdrawal_rate_pct=4))
    assert m(r, "fire_number") == Decimal(15_000_000)
    already = retirement.fire(retirement.FireInput(current_investments=20_000_000))
    assert m(already, "years_to_fire") == 0


# ---- Loans -----------------------------------------------------------------------------------


def test_emi_known_value_and_schedule_clears_loan() -> None:
    r = loans.emi(loans.EmiInput(loan_amount=2_500_000, annual_rate_pct=Decimal("8.5"), tenure_months=240))
    assert m(r, "emi") == Decimal("21695.58")
    schedule = r.tables[0].rows
    assert schedule[-1]["balance"] == 0
    assert near(sum(Decimal(row["principal"]) for row in schedule), "2500000", "0.05")


def test_emi_zero_rate() -> None:
    r = loans.emi(loans.EmiInput(loan_amount=120_000, annual_rate_pct=0, tenure_months=12))
    assert m(r, "emi") == Decimal(10_000)


def test_debt_payments_below_interest_raise_instead_of_looping() -> None:
    # Legacy bug: the payoff loop never ended when minimums didn't cover interest.
    with pytest.raises(CalculationError):
        loans.debt_repayment(
            loans.DebtRepaymentInput(
                debts=[
                    loans.Debt(
                        name="Card",
                        balance=Decimal(100_000),
                        annual_rate_pct=Decimal(36),
                        minimum_payment=Decimal(1000),
                    )
                ],
                extra_monthly_payment=0,
            )
        )


def test_avalanche_never_costs_more_interest_than_snowball() -> None:
    debts = [
        loans.Debt(
            name="Small cheap",
            balance=Decimal(20_000),
            annual_rate_pct=Decimal(10),
            minimum_payment=Decimal(1000),
        ),
        loans.Debt(
            name="Big dear",
            balance=Decimal(200_000),
            annual_rate_pct=Decimal(36),
            minimum_payment=Decimal(8000),
        ),
    ]
    av = loans.debt_repayment(loans.DebtRepaymentInput(debts=debts, strategy="avalanche"))
    sb = loans.debt_repayment(loans.DebtRepaymentInput(debts=debts, strategy="snowball"))
    assert Decimal(m(av, "total_interest")) <= Decimal(m(sb, "total_interest"))
    assert sb.tables[0].rows[0]["debt"] == "Small cheap"


def test_rent_vs_buy_follows_the_numbers() -> None:
    cheap_rent = loans.rent_vs_buy(loans.RentVsBuyInput(home_price=10_000_000, monthly_rent=10_000))
    assert m(cheap_rent, "verdict") == "Renting"
    cheap_home = loans.rent_vs_buy(
        loans.RentVsBuyInput(home_price=1_000_000, monthly_rent=50_000, appreciation_pct=8)
    )
    assert m(cheap_home, "verdict") == "Buying"


# ---- Protection ------------------------------------------------------------------------------


def test_emergency_fund_months_rule() -> None:
    r = protection.emergency_fund(
        protection.EmergencyFundInput(
            monthly_essential_expenses=40_000, income_stability="self_employed", dependents=5
        )
    )
    assert m(r, "months_recommended") == 15  # 12 + capped 3
    assert m(r, "target") == Decimal(600_000)


def test_insurance_needs_zero_real_return_is_plain_sum() -> None:
    r = protection.insurance_needs(
        protection.InsuranceNeedsInput(
            annual_family_expenses=500_000,
            years_of_support=20,
            inflation_pct=6,
            return_on_cover_pct=6,
            outstanding_loans=0,
            future_goals=0,
            existing_investments=0,
        )
    )
    assert m(r, "total_need") == Decimal(10_000_000)


def test_term_insurance_has_no_fabricated_premiums() -> None:
    # Legacy showed made-up premiums from named insurers.
    r = protection.term_insurance(protection.TermInsuranceInput(age=30, annual_income=1_000_000))
    assert m(r, "recommended_cover") == Decimal(20_000_000)
    assert not any("premium" in x.key for x in r.metrics)


def test_financial_health_perfect_score() -> None:
    r = protection.financial_health(
        protection.FinancialHealthInput(
            age=30,
            monthly_income=100_000,
            monthly_expenses=40_000,
            monthly_emis=0,
            emergency_fund=1_000_000,
            total_investments=5_000_000,
            life_cover=20_000_000,
            has_health_insurance=True,
        )
    )
    assert m(r, "score") == 100
    assert r.notes == []


# ---- Everyday --------------------------------------------------------------------------------


def test_percentage_modes() -> None:
    assert m(everyday.percentage(everyday.PercentageInput(mode="percent_of", a=20, b=500)), "result") == 100
    assert m(everyday.percentage(everyday.PercentageInput(mode="what_percent", a=50, b=200)), "result") == 25
    change = everyday.percentage(everyday.PercentageInput(mode="change", a=200, b=150))
    assert change.metrics[0].label == "Decrease" and m(change, "result") == 25
    with pytest.raises(CalculationError):
        everyday.percentage(everyday.PercentageInput(mode="what_percent", a=1, b=0))


def test_tip_split() -> None:
    r = everyday.tip(everyday.TipInput(bill_amount=1000, tip_pct=10, people=3))
    assert m(r, "per_person") == Decimal("366.67")


def test_budget_flags_overspend() -> None:
    r = everyday.budget(
        everyday.BudgetInput(
            monthly_income=50_000,
            items=[
                everyday.BudgetItem(name="Rent", amount=Decimal(40_000), bucket="needs"),
                everyday.BudgetItem(name="Fun", amount=Decimal(20_000), bucket="wants"),
            ],
        )
    )
    assert r.metrics[-1].label == "Overspent" and m(r, "unallocated") == Decimal(10_000)
    assert any("more than you earn" in n for n in r.notes)


def test_net_worth() -> None:
    r = everyday.net_worth(everyday.NetWorthInput())
    assert m(r, "net_worth") == Decimal(700_000)


def test_inputs_reject_unknown_fields_and_bad_values() -> None:
    with pytest.raises(ValidationError):
        investing.SipInput.model_validate({"monthly_investment": 1000, "evil": 1})
    with pytest.raises(ValidationError):
        investing.SipInput.model_validate({"monthly_investment": -1})
    with pytest.raises(ValidationError):
        investing.SipInput.model_validate({"years": 61})


# ---- Tax ------------------------------------------------------------------------------------


def test_hra_calculator() -> None:
    r = tax.hra(
        tax.HraInput(
            basic_monthly=Decimal(50_000),
            hra_monthly=Decimal(20_000),
            rent_monthly=Decimal(25_000),
            metro=True,
        )
    )
    # Least of 2.4L received, 3L - 60k = 2.4L, and 3L (50% of basic): 2.4L tax-free.
    assert (m(r, "exempt"), m(r, "taxable")) == (240_000, 0)
    assert m(r, "saving") == Decimal("74880")  # 30% + cess


@pytest.mark.parametrize(
    ("asset", "months", "exemption_used", "rate", "tax_due"),
    [
        ("listed_equity", 18, 0, "12.5% above ₹1.25 lakh", Decimal("22750")),  # (3L - 1.25L) x 12.5% x 1.04
        ("listed_equity", 18, 125_000, "12.5% above ₹1.25 lakh", Decimal("39000")),  # exemption already used
        ("listed_equity", 6, 0, "20%", Decimal("62400")),
        ("debt_fund", 60, 0, "Your slab rate", Decimal("93600")),  # always slab
        ("property", 18, 0, "Your slab rate", Decimal("93600")),  # property needs over 24 months
        ("property", 30, 0, "12.5%", Decimal("39000")),
    ],
)
def test_capital_gains_calculator(
    asset: str, months: int, exemption_used: int, rate: str, tax_due: Decimal
) -> None:
    r = tax.capital_gains(
        tax.CapitalGainsInput(
            asset=asset,  # type: ignore[arg-type]
            purchase_value=Decimal(500_000),
            sale_value=Decimal(800_000),
            months_held=months,
            exemption_used=Decimal(exemption_used),
        )
    )
    assert (m(r, "gain"), m(r, "rate"), m(r, "tax")) == (300_000, rate, tax_due)


def test_capital_loss_is_not_taxed() -> None:
    r = tax.capital_gains(tax.CapitalGainsInput(purchase_value=Decimal(500_000), sale_value=Decimal(400_000)))
    assert (m(r, "gain"), m(r, "tax")) == (-100_000, 0)


def test_tax_saving_calculator_matches_planner() -> None:
    r = tax.tax_saving(
        tax.TaxSavingInput(salary=Decimal(1_500_000), sec_80c=Decimal(0), health_premium=Decimal(0))
    )
    assert (m(r, "new_tax"), m(r, "old_tax"), m(r, "better")) == (97_500, 257_400, "New regime")
    assert m(r, "break_even") == 544_000
