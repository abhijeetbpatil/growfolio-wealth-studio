"""Income tax for one person, one year, one regime. Pure and deterministic; every rupee is explained.

Order of work, as the Act does it: income under each head -> gross total income -> deductions (which
can't reduce gains taxed at special rates) -> total income -> slab tax + special-rate tax -> 87A rebate
-> surcharge with marginal relief -> 4% cess -> rounded to the nearest ₹10 (section 288B).
"""

from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal

from app.modules.tax_planner.domain.inputs import TaxInputs
from app.modules.tax_planner.domain.rules import AgeGroup, Regime, RegimeRules, Slab, TaxYear

ZERO = Decimal(0)
ONE = Decimal(1)
TEN = Decimal(10)


@dataclass(frozen=True, slots=True)
class Line:
    key: str
    label: str
    amount: Decimal


@dataclass(frozen=True, slots=True)
class HraResult:
    exempt: Decimal
    taxable: Decimal
    limited_by: str  # "received", "rent" or "basic_share": whichever of the three is lowest
    received: Decimal
    rent_over_tenth_of_basic: Decimal
    share_of_basic: Decimal


@dataclass(frozen=True, slots=True)
class RegimeResult:
    regime: Regime
    gross_income: Decimal  # every receipt that counts as income, before exemptions
    income: list[Line]  # by head, after exemptions and standard deductions
    gross_total_income: Decimal
    deductions: list[Line]
    total_income: Decimal
    tax: list[Line]  # slab tax, special-rate tax, rebate, surcharge, cess, as signed amounts
    total_tax: Decimal
    hra: HraResult | None = None
    notes: list[str] = field(default_factory=list)

    @property
    def effective_rate_pct(self) -> Decimal:
        return ZERO if not self.gross_income else self.total_tax / self.gross_income * 100


def rupees(v: Decimal) -> Decimal:
    return v.quantize(ONE, ROUND_HALF_UP)


# ---- Building blocks ------------------------------------------------------------------------


def slab_tax(income: Decimal, slabs: tuple[Slab, ...]) -> Decimal:
    tax, lower = ZERO, ZERO
    for s in slabs:
        top = income if s.upto is None else min(income, s.upto)
        if top > lower:
            tax += (top - lower) * s.rate
        if s.upto is None or income <= s.upto:
            break
        lower = s.upto
    return tax


def slab_rate(income: Decimal, slabs: tuple[Slab, ...]) -> Decimal:
    """Rate on the next rupee above `income`."""
    return next(s.rate for s in slabs if s.upto is None or income < s.upto)


def basic_exemption(slabs: tuple[Slab, ...]) -> Decimal:
    first = slabs[0]
    return first.upto if first.rate == 0 and first.upto is not None else ZERO


def hra_exemption(basic: Decimal, received: Decimal, rent: Decimal, metro: bool) -> HraResult:
    """Section 10(13A): the least of HRA received, rent over 10% of basic, and 50% (metro) or 40%."""
    parts = {
        "received": received,
        "rent": max(ZERO, rent - basic / 10),
        "basic_share": basic * (Decimal("0.5") if metro else Decimal("0.4")),
    }
    limited_by = min(parts, key=lambda k: parts[k])
    exempt = parts[limited_by]
    return HraResult(
        exempt=exempt,
        taxable=received - exempt,
        limited_by=limited_by,
        received=received,
        rent_over_tenth_of_basic=parts["rent"],
        share_of_basic=parts["basic_share"],
    )


def _surcharge_band(income: Decimal, r: RegimeRules) -> tuple[Decimal, Decimal, Decimal]:
    """(rate, band threshold, rate just below the threshold) for `income`."""
    rate, threshold, below = ZERO, ZERO, ZERO
    for limit, band_rate in r.surcharge:
        if income > limit:
            below, rate, threshold = rate, band_rate, limit
    return rate, threshold, below


@dataclass(frozen=True, slots=True)
class _Parts:
    """Total income split by how it is taxed."""

    slab: Decimal  # normal income after deductions
    stcg_equity: Decimal  # 111A
    ltcg_equity: Decimal  # 112A, before the yearly exemption
    ltcg_other: Decimal  # 112

    @property
    def total(self) -> Decimal:
        return self.slab + self.stcg_equity + self.ltcg_equity + self.ltcg_other

    def reduced_to(self, target: Decimal) -> "_Parts":
        """The same income cut down to `target`, slab income first."""
        cut = self.total - target
        values = [self.slab, self.ltcg_other, self.ltcg_equity, self.stcg_equity]
        for idx, v in enumerate(values):
            take = min(v, cut)
            values[idx] = v - take
            cut -= take
        return _Parts(slab=values[0], ltcg_other=values[1], ltcg_equity=values[2], stcg_equity=values[3])


@dataclass(frozen=True, slots=True)
class _Tax:
    slab: Decimal
    special: Decimal
    rebate: Decimal
    rebate_is_marginal_relief: bool

    @property
    def slab_net(self) -> Decimal:
        # The rebate comes off slab tax first; only the old regime lets it spill onto 111A tax.
        return max(ZERO, self.slab - self.rebate)

    @property
    def special_net(self) -> Decimal:
        return self.special - max(ZERO, self.rebate - self.slab)

    @property
    def net(self) -> Decimal:
        return self.slab_net + self.special_net


def _tax_before_surcharge(p: _Parts, year: TaxYear, r: RegimeRules, age: AgeGroup, resident: bool) -> _Tax:
    slabs = r.slabs[age]
    gains = [p.stcg_equity, p.ltcg_other, max(ZERO, p.ltcg_equity - year.ltcg_equity_exemption)]
    if resident:
        # Residents whose other income is below the tax-free limit use the unused part against
        # special-rate gains, highest rate first.
        unused = max(ZERO, basic_exemption(slabs) - p.slab)
        for k, g in enumerate(gains):
            used = min(unused, g)
            gains[k], unused = g - used, unused - used
    stcg, ltcg_oth, ltcg_eq = gains
    on_slab = slab_tax(p.slab, slabs)
    on_stcg = stcg * year.stcg_equity_rate
    special = on_stcg + (ltcg_eq + ltcg_oth) * year.ltcg_rate

    rebate, marginal = ZERO, False
    if resident:
        eligible = on_slab + (on_stcg if r.rebate_covers_stcg_equity else ZERO)
        if p.total <= r.rebate_income_limit:
            rebate = min(eligible, r.rebate_max)
        elif r.rebate_marginal_relief and on_slab > p.total - r.rebate_income_limit:
            # Earning a little over the limit must not cost more in tax than the extra income.
            rebate, marginal = on_slab - (p.total - r.rebate_income_limit), True
    return _Tax(slab=on_slab, special=special, rebate=rebate, rebate_is_marginal_relief=marginal)


def _surcharge(t: _Tax, rate: Decimal, year: TaxYear) -> Decimal:
    return t.slab_net * rate + t.special_net * min(rate, year.special_surcharge_cap)


# ---- The calculation ------------------------------------------------------------------------


def compute(i: TaxInputs, year: TaxYear, regime: Regime) -> RegimeResult:
    r = year.regime(regime)
    old_style = r.allows_deductions
    notes: list[str] = []

    # Salary
    hra = None
    if old_style and i.hra_received and i.rent_paid:
        hra = hra_exemption(i.basic_salary, i.hra_received, i.rent_paid, i.metro)
    after_hra = i.salary - (hra.exempt if hra else ZERO)
    standard = min(r.standard_deduction, after_hra)
    prof_tax = min(i.professional_tax, year.limit_professional_tax) if old_style else ZERO
    salary = max(ZERO, after_hra - standard - prof_tax)

    # House property: 30% of rent for repairs, then interest. A loss offsets other income only in the
    # old regime, and only up to ₹2 lakh a year.
    house = i.let_out_rent * (1 - year.let_out_standard_deduction) - i.let_out_interest
    if old_style:
        house -= min(i.self_occupied_interest, year.limit_self_occupied_interest)
        house = max(house, -year.limit_house_loss_setoff)
    else:
        # ponytail: the disallowed let-out loss isn't carried forward here; the ITR does that.
        house = max(house, ZERO)

    other = i.savings_interest + i.deposit_interest + i.dividends + i.other_income
    normal = max(ZERO, salary + house + i.business_income + other + i.stcg_other)
    special = i.stcg_equity + i.ltcg_equity + i.ltcg_other

    income = [
        Line("salary", "Salary after standard deduction and exemptions", salary),
        Line("house_property", "House property", house),
        Line("business", "Business or profession", i.business_income),
        Line("other_sources", "Interest, dividends and other income", other),
        Line("capital_gains", "Capital gains", i.stcg_other + special),
    ]

    deductions = [
        Line(
            "80ccd_2",
            "Employer's NPS contribution (80CCD(2))",
            min(i.employer_nps, i.basic_salary * r.employer_nps_pct),
        )
    ]
    if old_style:
        senior = i.age_group is not AgeGroup.UNDER_60
        own_cover = year.limit_80d_senior if senior else year.limit_80d
        parents_cover = year.limit_80d_senior if i.parents_senior else year.limit_80d
        if senior and i.resident:
            interest = Line(
                "80ttb",
                "Interest for senior citizens (80TTB)",
                min(i.savings_interest + i.deposit_interest, year.limit_80ttb),
            )
        else:
            interest = Line(
                "80tta", "Savings account interest (80TTA)", min(i.savings_interest, year.limit_80tta)
            )
        deductions += [
            Line("80c", "Investments and payments (80C)", min(i.sec_80c, year.limit_80c)),
            Line(
                "80ccd_1b",
                "Your extra NPS contribution (80CCD(1B))",
                min(i.sec_80ccd_1b, year.limit_80ccd_1b),
            ),
            Line("80d_self", "Health insurance (80D)", min(i.health_premium_self, own_cover)),
            Line(
                "80d_parents", "Parents' health insurance (80D)", min(i.health_premium_parents, parents_cover)
            ),
            Line("80e", "Education loan interest (80E)", i.education_loan_interest),
            Line("80g", "Donations (80G)", i.donations),
            interest,
            Line("other", "Other deductions", i.other_deductions),
        ]
        if i.rent_paid and not i.hra_received:
            # 80GG: rent with no HRA. Least of ₹5,000 a month, 25% of adjusted income, rent over 10%.
            adjusted = max(ZERO, normal - sum((d.amount for d in deductions), ZERO))
            deductions.append(
                Line(
                    "80gg",
                    "Rent paid without HRA (80GG)",
                    max(ZERO, min(year.limit_80gg, adjusted / 4, i.rent_paid - adjusted / 10)),
                )
            )
    claimed = sum((d.amount for d in deductions), ZERO)
    allowed = min(claimed, normal)  # deductions never touch special-rate gains
    if allowed < claimed:
        notes.append(
            "Your deductions are more than your income taxed at slab rates, so only part of them counts."
        )
    deductions = [d for d in deductions if d.amount]

    parts = _Parts(
        slab=normal - allowed, stcg_equity=i.stcg_equity, ltcg_equity=i.ltcg_equity, ltcg_other=i.ltcg_other
    )
    t = _tax_before_surcharge(parts, year, r, i.age_group, i.resident)

    rate, threshold, below = _surcharge_band(parts.total, r)
    surcharge = _surcharge(t, rate, year)
    relief = ZERO
    if surcharge:
        # Marginal relief: crossing a surcharge band can't cost more than the income above it.
        at_threshold = _tax_before_surcharge(parts.reduced_to(threshold), year, r, i.age_group, i.resident)
        ceiling = at_threshold.net + _surcharge(at_threshold, below, year) + (parts.total - threshold)
        relief = max(ZERO, t.net + surcharge - ceiling)
    cess = (t.net + surcharge - relief) * year.cess
    total = rupees((t.net + surcharge - relief + cess) / TEN) * TEN

    tax = [
        Line("slab", "Tax at slab rates", t.slab),
        Line("special", "Tax on capital gains at special rates", t.special),
        Line(
            "rebate",
            "Marginal relief on the 87A rebate"
            if t.rebate_is_marginal_relief
            else "Rebate under section 87A",
            -t.rebate,
        ),
        Line("surcharge", "Surcharge", surcharge),
        Line("surcharge_relief", "Marginal relief on surcharge", -relief),
        Line("cess", "Health and education cess (4%)", cess),
    ]
    return RegimeResult(
        regime=regime,
        gross_income=i.salary + i.let_out_rent + i.business_income + other + i.stcg_other + special,
        income=[line for line in income if line.amount],
        gross_total_income=normal + special,
        deductions=[Line(d.key, d.label, rupees(d.amount)) for d in deductions],
        total_income=parts.total,
        tax=[Line(line.key, line.label, rupees(line.amount)) for line in tax if line.amount],
        total_tax=total,
        hra=hra,
        notes=notes,
    )


def marginal_rate_pct(i: TaxInputs, year: TaxYear, regime: Regime, base: RegimeResult) -> Decimal:
    """Tax on the next ₹10,000 of ordinary income, as a percentage. Includes rebate effects and cess."""
    step = Decimal(10_000)
    bumped = compute(i.model_copy(update={"other_income": i.other_income + step}), year, regime)
    return (bumped.total_tax - base.total_tax) / step * 100
