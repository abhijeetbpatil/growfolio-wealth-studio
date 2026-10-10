"""Shared input types, result envelope and money maths for every calculator.

Conventions, applied everywhere so calculators agree with each other:
- Rates are entered as annual percentages (12 means 12%).
- Monthly cash flows use the nominal monthly rate annual/12 (the AMFI-style convention Indian SIP
  calculators use) and are paid at the start of each month (annuity due). A lump sum invested
  alongside monthly flows compounds at the same monthly rate; a stand-alone lump sum compounds yearly.
- Arithmetic is Decimal end to end. Values are rounded to paise only when they enter the result.
"""

from collections.abc import Mapping, Sequence
from decimal import ROUND_HALF_UP, Decimal
from typing import Annotated, Any, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

ZERO = Decimal(0)
ONE = Decimal(1)
HUNDRED = Decimal(100)
CENT = Decimal("0.01")
MAX_RUPEES = Decimal("1e12")


class CalculationError(ValueError):
    """Inputs are individually valid but have no meaningful answer (e.g. a debt that never clears)."""


# ---- Inputs ---------------------------------------------------------------------------------
# `unit` drives how the frontend renders a field and how agents describe it.

Rupees = Annotated[Decimal, Field(ge=0, le=MAX_RUPEES, decimal_places=2, json_schema_extra={"unit": "inr"})]
Rate = Annotated[Decimal, Field(ge=0, le=50, decimal_places=2, json_schema_extra={"unit": "pct"})]
Percent = Annotated[Decimal, Field(ge=0, le=100, decimal_places=2, json_schema_extra={"unit": "pct"})]
Years = Annotated[int, Field(ge=1, le=60, json_schema_extra={"unit": "years"})]
Months = Annotated[int, Field(ge=1, le=720, json_schema_extra={"unit": "months"})]
Age = Annotated[int, Field(ge=0, le=100, json_schema_extra={"unit": "age"})]
Label = Annotated[str, Field(min_length=1, max_length=60)]


class CalcInput(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_default=True)


# ---- Result envelope ------------------------------------------------------------------------

Kind = Literal["inr", "pct", "years", "months", "number", "text"]


def _round(v: Decimal) -> Decimal:
    q = v.quantize(CENT, ROUND_HALF_UP)
    return q.quantize(ONE) if q == q.to_integral_value() else q


Num = Annotated[Decimal, AfterValidator(_round)]
Value = Num | str


class Metric(BaseModel):
    key: str
    label: str
    value: Value
    kind: Kind
    emphasis: bool = False


class Column(BaseModel):
    key: str
    label: str
    kind: Kind


class Table(BaseModel):
    """Rows keyed by column. With a chart, the first column is the x-axis and money columns are series."""

    key: str
    title: str
    columns: list[Column]
    rows: list[dict[str, Value]]
    chart: Literal["none", "area", "bar"] = "none"


class CalcResult(BaseModel):
    metrics: list[Metric]
    tables: list[Table] = []
    notes: list[str] = []


def metric(
    key: str, label: str, value: Decimal | int | str, kind: Kind = "inr", emphasis: bool = False
) -> Metric:
    return Metric(
        key=key,
        label=label,
        value=value if isinstance(value, str) else Decimal(value),
        kind=kind,
        emphasis=emphasis,
    )


def table(
    key: str,
    title: str,
    columns: list[tuple[str, str, Kind]],
    rows: Sequence[Mapping[str, Any]],
    chart: Literal["none", "area", "bar"] = "none",
) -> Table:
    return Table(
        key=key,
        title=title,
        columns=[Column(key=k, label=label, kind=kind) for k, label, kind in columns],
        rows=[{k: v if isinstance(v, str) else Decimal(v) for k, v in r.items()} for r in rows],
        chart=chart,
    )


# ---- Money maths ----------------------------------------------------------------------------


def pct(value: Decimal) -> Decimal:
    """12 -> 0.12"""
    return value / HUNDRED


def monthly(annual_pct: Decimal) -> Decimal:
    """Nominal monthly rate from an annual percentage."""
    return annual_pct / 1200


def fv_annuity_due(payment: Decimal, r: Decimal, n: int) -> Decimal:
    """Future value of `n` payments made at the start of each period."""
    if r == 0:
        return payment * n
    return payment * ((1 + r) ** n - 1) / r * (1 + r)


def pv_annuity_due(payment: Decimal, r: Decimal, n: int) -> Decimal:
    """Present value of `n` payments made at the start of each period. Works for r <= 0 too."""
    if r == 0:
        return payment * n
    return payment * (1 - (1 + r) ** -n) / r * (1 + r)


def payment_for_fv(target: Decimal, r: Decimal, n: int) -> Decimal:
    """Start-of-period payment that grows to `target` after `n` periods."""
    return target / fv_annuity_due(ONE, r, n)


def real_rate(nominal: Decimal, inflation: Decimal) -> Decimal:
    """Exact (Fisher) real rate from per-period fractions: (1+n)/(1+i) - 1."""
    return (1 + nominal) / (1 + inflation) - 1
