"""Expected figures are worked by hand from the Finance Act 2025 rates, not taken from the code."""

from datetime import date
from decimal import Decimal as D

import pytest
from pydantic import ValidationError

from app.modules.tax_planner.domain.advice import advance_tax, compare, recommendations
from app.modules.tax_planner.domain.inputs import TaxInputs
from app.modules.tax_planner.domain.rules import YEARS, AgeGroup, Regime, TaxYear, current_year
from app.modules.tax_planner.domain.tax import compute, hra_exemption

FY25, FY26 = YEARS["2025-26"], YEARS["2026-27"]


def tax(regime: Regime, year: TaxYear = FY26, **inputs: object) -> D:
    return compute(TaxInputs.model_validate(inputs), year, regime).total_tax


@pytest.mark.parametrize("year", [FY25, FY26])
def test_new_regime_salary_up_to_12_75_lakh_is_tax_free(year: TaxYear) -> None:
    assert tax(Regime.NEW, year, salary=1_275_000) == 0


def test_87a_marginal_relief_just_above_12_lakh() -> None:
    # Total income 12.1L: slab tax 61,500 is capped at the 10,000 earned above 12L, plus 4% cess.
    r = compute(TaxInputs(salary=D(1_285_000)), FY26, Regime.NEW)
    assert r.total_income == 1_210_000
    assert {line.key: line.amount for line in r.tax} == {"slab": 61_500, "rebate": -51_500, "cess": 400}
    assert r.tax[1].label == "Marginal relief on the 87A rebate"
    assert r.total_tax == 10_400


def test_slab_tax_in_both_regimes() -> None:
    # New: 14.25L -> 20k + 40k + 33,750. Old: 14.5L -> 12.5k + 1L + 1.35L. Both plus 4% cess.
    assert tax(Regime.NEW, salary=1_500_000) == 97_500
    assert tax(Regime.OLD, salary=1_500_000) == 257_400


def test_old_regime_deductions_are_capped() -> None:
    r = compute(
        TaxInputs(
            salary=D(1_500_000),
            professional_tax=D(3_000),  # capped at 2,500
            sec_80c=D(200_000),  # capped at 1.5L
            sec_80ccd_1b=D(50_000),
            health_premium_self=D(40_000),  # capped at 25k under 60
        ),
        FY26,
        Regime.OLD,
    )
    # 15L - 50k - 2.5k - 1.5L - 50k - 25k = 12,22,500 -> 12.5k + 1L + 66,750 = 1,79,250 + cess
    assert r.total_income == 1_222_500
    assert r.total_tax == 186_420
    # None of these count in the new regime.
    assert tax(Regime.NEW, salary=1_500_000, professional_tax=3_000, sec_80c=200_000) == 97_500


def test_senior_slabs_80ttb_and_rebate() -> None:
    # 5L of deposit interest less 50k under 80TTB leaves 4.5L: under 5L, so the rebate clears it.
    assert tax(Regime.OLD, age_group="senior", deposit_interest=500_000) == 0
    # Super seniors pay nothing to 5L, then 20%: 80,000 on 9L, plus cess.
    assert tax(Regime.OLD, age_group="super_senior", other_income=900_000) == 83_200
    # The new regime has one set of slabs for every age.
    assert tax(Regime.NEW, age_group="super_senior", other_income=900_000) == tax(
        Regime.NEW, other_income=900_000
    )


def test_unused_basic_exemption_absorbs_gains_for_residents_only() -> None:
    assert tax(Regime.NEW, stcg_equity=300_000) == 0
    # Non-residents get neither the offset nor the 87A rebate: 3L at 20% plus cess.
    assert tax(Regime.NEW, resident=False, stcg_equity=300_000) == 62_400


def test_ltcg_exemption_and_special_rate() -> None:
    # Salary leaves 19.25L at slab rates: 2L. LTCG (5L - 1.25L) at 12.5%: 46,875. Plus cess.
    assert tax(Regime.NEW, salary=2_000_000, ltcg_equity=500_000) == 241_150


def test_87a_rebate_never_covers_special_rate_gains_in_the_new_regime() -> None:
    # Total income 10L is under 12L, but only the 20k of slab tax is rebated; 111A tax stays.
    assert tax(Regime.NEW, salary=875_000, stcg_equity=200_000) == 41_600
    # Old regime: 10.25L is over 5L, so no rebate at all. 77,500 + 40,000 + cess.
    assert tax(Regime.OLD, salary=875_000, stcg_equity=200_000) == 122_200


def test_surcharge_marginal_relief() -> None:
    # 51.25L: 11,17,500 tax + 10% surcharge, cut so the total exceeds the 50L figure by only 1.25L.
    r = compute(TaxInputs(salary=D(5_200_000)), FY26, Regime.NEW)
    lines = {line.key: line.amount for line in r.tax}
    assert (lines["surcharge"], lines["surcharge_relief"]) == (111_750, -24_250)
    assert r.total_tax == 1_253_200


def test_new_regime_surcharge_stops_at_25_percent() -> None:
    r = compute(TaxInputs(other_income=D(60_000_000)), FY26, Regime.NEW)
    lines = {line.key: line.amount for line in r.tax}
    assert lines["surcharge"] == lines["slab"] * D("0.25")


def test_house_property() -> None:
    # Old: self-occupied interest capped at 2L comes off; new: ignored.
    assert tax(Regime.OLD, salary=1_500_000, self_occupied_interest=300_000) == 195_000
    assert tax(Regime.NEW, salary=1_500_000, self_occupied_interest=300_000) == 97_500
    # Let-out: 30% of rent for repairs, then interest.
    r = compute(TaxInputs(let_out_rent=D(300_000), let_out_interest=D(50_000)), FY26, Regime.NEW)
    assert (r.income[0].key, r.income[0].amount) == ("house_property", 160_000)


def test_hra_exemption_is_the_least_of_three() -> None:
    metro = hra_exemption(D(600_000), D(300_000), D(360_000), metro=True)
    assert (metro.exempt, metro.taxable) == (300_000, 0)
    other = hra_exemption(D(600_000), D(300_000), D(360_000), metro=False)
    assert (other.exempt, other.taxable, other.limited_by) == (240_000, 60_000, "basic_share")
    low_rent = hra_exemption(D(600_000), D(300_000), D(100_000), metro=True)
    assert (low_rent.exempt, low_rent.limited_by) == (40_000, "rent")


def test_hra_counts_only_in_the_old_regime_and_80gg_covers_rent_without_hra() -> None:
    with_hra = TaxInputs(
        salary=D(1_200_000),
        basic_salary=D(600_000),
        hra_received=D(300_000),
        rent_paid=D(360_000),
        metro=True,
    )
    assert compute(with_hra, FY26, Regime.OLD).hra is not None
    assert compute(with_hra, FY26, Regime.NEW).hra is None
    no_hra = compute(TaxInputs(business_income=D(1_000_000), rent_paid=D(240_000)), FY26, Regime.OLD)
    assert {d.key: d.amount for d in no_hra.deductions}["80gg"] == 60_000


def test_metro_list_grows_in_2026_27() -> None:
    assert "Pune" not in FY25.hra_metro_cities
    assert {"Pune", "Bengaluru", "Hyderabad", "Ahmedabad", "Mumbai"} <= set(FY26.hra_metro_cities)


def test_salary_parts_cannot_exceed_salary() -> None:
    with pytest.raises(ValidationError) as e:
        TaxInputs(salary=D(100), basic_salary=D(200))
    assert e.value.errors()[0]["loc"] == ("basic_salary",)


def test_compare_and_break_even() -> None:
    c = compare(TaxInputs(salary=D(1_500_000)), FY26)
    assert (c.better, c.difference) == (Regime.NEW, 159_900)
    # Old needs taxable income of 9,06,250 to match 97,500: 5,43,750 more deductions, to the next 1,000.
    assert c.break_even_deductions == 544_000
    matched = compare(TaxInputs(salary=D(1_500_000), other_deductions=D(544_000)), FY26)
    assert matched.better in (None, Regime.OLD)


def test_recommendations_use_real_savings() -> None:
    i = TaxInputs(salary=D(1_500_000), basic_salary=D(750_000))
    recs = recommendations(i, FY26, compare(i, FY26), Regime.OLD)
    # 80C alone can't make the old regime win here, so it isn't suggested.
    assert [(r.key, r.saving) for r in recs] == [("switch_regime", 159_900), ("employer_nps", 16_380)]
    assert recs[1].amount == 105_000  # 14% of basic


def test_harvesting_suggested_for_investors_with_unused_exemption() -> None:
    i = TaxInputs(salary=D(1_500_000), ltcg_equity=D(25_000))
    by_key = {r.key: r for r in recommendations(i, FY26, compare(i, FY26), Regime.NEW)}
    assert by_key["harvest_ltcg"].amount == 100_000
    assert by_key["harvest_ltcg"].saving == 13_000  # 12.5% + cess


def test_advance_tax_schedule() -> None:
    i = TaxInputs(business_income=D(2_000_000))
    total = compute(i, FY25, Regime.NEW).total_tax
    assert total == 208_000
    a = advance_tax(i, FY25, total, date(2025, 10, 1))
    assert [(x.cumulative_amount, x.status) for x in a.instalments] == [
        (31_200, "short"),
        (93_600, "short"),
        (156_000, "next"),
        (208_000, "upcoming"),
    ]
    paid = advance_tax(i.model_copy(update={"advance_tax_paid": D(31_200)}), FY25, total, date(2025, 10, 1))
    assert [x.status for x in paid.instalments][:2] == ["paid", "short"]
    assert paid.balance == 176_800


def test_advance_tax_exemptions() -> None:
    presumptive = TaxInputs(business_income=D(2_000_000), presumptive_business=True)
    schedule = advance_tax(presumptive, FY25, D(208_000), date(2025, 4, 1)).instalments
    assert [x.cumulative_pct for x in schedule] == [100]
    pensioner = TaxInputs(age_group=AgeGroup.SENIOR, other_income=D(2_000_000))
    assert advance_tax(pensioner, FY25, D(200_000), date(2025, 4, 1)).reason == "senior_exempt"
    assert (
        advance_tax(TaxInputs(tds=D(95_000)), FY25, D(100_000), date(2025, 4, 1)).reason == "below_threshold"
    )


def test_current_year_picks_the_nearest_supported_year() -> None:
    assert current_year(date(2026, 10, 10)) is FY26
    assert current_year(date(2025, 4, 1)) is FY25
    assert current_year(date(2030, 1, 1)) is FY26
    assert current_year(date(2020, 1, 1)) is FY25
