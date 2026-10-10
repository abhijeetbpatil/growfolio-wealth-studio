from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict

from app.modules.tax_planner.domain.advice import AdvanceReason, InstalmentStatus, Kind
from app.modules.tax_planner.domain.inputs import TaxInputs
from app.modules.tax_planner.domain.rules import Regime


class TaxYearOut(BaseModel):
    code: str
    label: str
    statute: str
    starts: date
    ends: date
    is_current: bool
    hra_metro_cities: list[str]
    limit_80c: Decimal
    limit_80ccd_1b: Decimal
    limit_80d: Decimal
    limit_80d_senior: Decimal
    ltcg_equity_exemption: Decimal


class LineOut(BaseModel):
    key: str
    label: str
    amount: Decimal


class HraOut(BaseModel):
    exempt: Decimal
    taxable: Decimal
    limited_by: str
    received: Decimal
    rent_over_tenth_of_basic: Decimal
    share_of_basic: Decimal


class RegimeOut(BaseModel):
    regime: Regime
    gross_income: Decimal
    income: list[LineOut]
    gross_total_income: Decimal
    deductions: list[LineOut]
    total_deductions: Decimal
    total_income: Decimal
    tax: list[LineOut]
    total_tax: Decimal
    effective_rate_pct: Decimal
    marginal_rate_pct: Decimal
    hra: HraOut | None
    notes: list[str]


class RecommendationOut(BaseModel):
    key: str
    kind: Kind
    title: str
    detail: str
    saving: Decimal
    amount: Decimal | None


class InstalmentOut(BaseModel):
    due: date
    cumulative_pct: Decimal
    cumulative_amount: Decimal
    status: InstalmentStatus


class AdvanceTaxOut(BaseModel):
    required: bool
    reason: AdvanceReason
    liability: Decimal
    paid: Decimal
    balance: Decimal
    instalments: list[InstalmentOut]


class TaxReport(BaseModel):
    financial_year: str
    regime: Regime
    new: RegimeOut
    old: RegimeOut
    better: Regime | None
    difference: Decimal
    break_even_deductions: Decimal | None
    recommendations: list[RecommendationOut]
    advance_tax: AdvanceTaxOut


class TaxComputeIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    financial_year: str
    regime: Regime = Regime.NEW
    inputs: TaxInputs


class TaxPlanIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    regime: Regime
    inputs: TaxInputs


class TaxPlanOut(BaseModel):
    financial_year: str
    saved: bool
    """False until the user saves: the inputs are then suggestions from their profile."""
    regime: Regime
    inputs: TaxInputs
    updated_at: datetime | None
    report: TaxReport
