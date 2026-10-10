"""Indian income tax rules for resident and non-resident individuals, one entry per financial year.

Rules live in code rather than a table because they are law: a new year is a reviewed change with its
own tests, never an edit made at runtime. To add a year, append a `TaxYear` and extend the tests.

Section numbers are the familiar Income-tax Act, 1961 ones (80C, 87A, 111A...). From FY 2026-27 the
Income-tax Act, 2025 applies and renumbers them, but the amounts and rates carry over unchanged.
"""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import StrEnum


class AgeGroup(StrEnum):
    UNDER_60 = "under_60"
    SENIOR = "senior"  # 60 to 79 at any time in the year
    SUPER_SENIOR = "super_senior"  # 80 or over


class Regime(StrEnum):
    NEW = "new"
    OLD = "old"


@dataclass(frozen=True, slots=True)
class Slab:
    upto: Decimal | None  # None means no upper limit
    rate: Decimal  # fraction, 0.05 is 5%


def _slabs(*pairs: tuple[int | None, str]) -> tuple[Slab, ...]:
    return tuple(Slab(None if upto is None else Decimal(upto), Decimal(rate)) for upto, rate in pairs)


@dataclass(frozen=True, slots=True)
class RegimeRules:
    slabs: dict[AgeGroup, tuple[Slab, ...]]
    standard_deduction: Decimal
    rebate_income_limit: Decimal  # 87A: total income at or below this...
    rebate_max: Decimal  # ...gets up to this much tax back (residents only)
    rebate_marginal_relief: bool  # tax on slab income capped at the income above the limit
    rebate_covers_stcg_equity: bool  # whether 87A can absorb tax on 111A gains
    surcharge: tuple[tuple[Decimal, Decimal], ...]  # (income above, rate), ascending
    employer_nps_pct: Decimal  # 80CCD(2) cap as a share of basic + DA
    # HRA, 80GG, professional tax, self-occupied home loan interest, house loss set-off and the
    # Chapter VI-A deductions (80C, 80D...). The new regime allows none of them except 80CCD(2).
    allows_deductions: bool


@dataclass(frozen=True, slots=True)
class TaxYear:
    code: str  # "2025-26"
    statute: str
    starts: date
    ends: date
    new: RegimeRules
    old: RegimeRules
    cess: Decimal
    stcg_equity_rate: Decimal  # 111A
    ltcg_rate: Decimal  # 112A and 112
    ltcg_equity_exemption: Decimal  # 112A, per year
    special_surcharge_cap: Decimal  # surcharge on 111A/112A/112 gains never exceeds this
    limit_80c: Decimal
    limit_80ccd_1b: Decimal
    limit_80d: Decimal
    limit_80d_senior: Decimal
    limit_80tta: Decimal
    limit_80ttb: Decimal
    limit_self_occupied_interest: Decimal  # 24(b)
    limit_house_loss_setoff: Decimal
    limit_professional_tax: Decimal
    let_out_standard_deduction: Decimal  # 30% of annual value
    hra_metro_cities: tuple[str, ...]  # rent here and HRA can be up to 50% of basic, else 40%
    limit_80gg: Decimal  # rent paid with no HRA, per year
    advance_tax_threshold: Decimal
    advance_tax_instalments: tuple[tuple[date, Decimal], ...]  # (due date, cumulative share)

    def regime(self, regime: Regime) -> RegimeRules:
        return self.new if regime is Regime.NEW else self.old

    @property
    def label(self) -> str:
        return f"FY {self.code}"


# ---- Budget 2025 rules (Finance Act 2025). Budget 2026 left slabs, rebate and rates unchanged. ----

_NEW_SLABS = _slabs(
    (400_000, "0"),
    (800_000, "0.05"),
    (1_200_000, "0.10"),
    (1_600_000, "0.15"),
    (2_000_000, "0.20"),
    (2_400_000, "0.25"),
    (None, "0.30"),
)
_SURCHARGE_OLD = (
    (Decimal(5_000_000), Decimal("0.10")),
    (Decimal(10_000_000), Decimal("0.15")),
    (Decimal(20_000_000), Decimal("0.25")),
    (Decimal(50_000_000), Decimal("0.37")),
)

_NEW = RegimeRules(
    slabs=dict.fromkeys(AgeGroup, _NEW_SLABS),
    standard_deduction=Decimal(75_000),
    rebate_income_limit=Decimal(1_200_000),
    rebate_max=Decimal(60_000),
    rebate_marginal_relief=True,
    rebate_covers_stcg_equity=False,
    surcharge=_SURCHARGE_OLD[:3],  # capped at 25%
    employer_nps_pct=Decimal("0.14"),
    allows_deductions=False,
)
_OLD = RegimeRules(
    slabs={
        AgeGroup.UNDER_60: _slabs((250_000, "0"), (500_000, "0.05"), (1_000_000, "0.20"), (None, "0.30")),
        AgeGroup.SENIOR: _slabs((300_000, "0"), (500_000, "0.05"), (1_000_000, "0.20"), (None, "0.30")),
        AgeGroup.SUPER_SENIOR: _slabs((500_000, "0"), (1_000_000, "0.20"), (None, "0.30")),
    },
    standard_deduction=Decimal(50_000),
    rebate_income_limit=Decimal(500_000),
    rebate_max=Decimal(12_500),
    rebate_marginal_relief=False,
    rebate_covers_stcg_equity=True,
    surcharge=_SURCHARGE_OLD,
    employer_nps_pct=Decimal("0.10"),
    allows_deductions=True,
)


_METROS = ("Delhi", "Mumbai", "Kolkata", "Chennai")


def _budget_2025(code: str, start_year: int, statute: str, metros: tuple[str, ...]) -> TaxYear:
    end_year = start_year + 1
    return TaxYear(
        code=code,
        statute=statute,
        starts=date(start_year, 4, 1),
        ends=date(end_year, 3, 31),
        new=_NEW,
        old=_OLD,
        cess=Decimal("0.04"),
        stcg_equity_rate=Decimal("0.20"),
        ltcg_rate=Decimal("0.125"),
        ltcg_equity_exemption=Decimal(125_000),
        special_surcharge_cap=Decimal("0.15"),
        limit_80c=Decimal(150_000),
        limit_80ccd_1b=Decimal(50_000),
        limit_80d=Decimal(25_000),
        limit_80d_senior=Decimal(50_000),
        limit_80tta=Decimal(10_000),
        limit_80ttb=Decimal(50_000),
        limit_self_occupied_interest=Decimal(200_000),
        limit_house_loss_setoff=Decimal(200_000),
        limit_professional_tax=Decimal(2_500),
        let_out_standard_deduction=Decimal("0.30"),
        hra_metro_cities=metros,
        limit_80gg=Decimal(60_000),
        advance_tax_threshold=Decimal(10_000),
        advance_tax_instalments=(
            (date(start_year, 6, 15), Decimal("0.15")),
            (date(start_year, 9, 15), Decimal("0.45")),
            (date(start_year, 12, 15), Decimal("0.75")),
            (date(end_year, 3, 15), Decimal(1)),
        ),
    )


YEARS: dict[str, TaxYear] = {
    y.code: y
    for y in (
        _budget_2025("2025-26", 2025, "Income-tax Act, 1961", _METROS),
        # Income-tax Rules, 2026 add four cities to the 50% HRA list.
        _budget_2025(
            "2026-27", 2026, "Income-tax Act, 2025", (*_METROS, "Bengaluru", "Hyderabad", "Pune", "Ahmedabad")
        ),
    )
}


def year_containing(d: date) -> TaxYear | None:
    return next((y for y in YEARS.values() if y.starts <= d <= y.ends), None)


def current_year(today: date) -> TaxYear:
    """The year `today` falls in, or the nearest supported one either side of it."""
    found = year_containing(today)
    if found:
        return found
    ordered = sorted(YEARS.values(), key=lambda y: y.starts)
    return ordered[0] if today < ordered[0].starts else ordered[-1]
