from datetime import date
from decimal import Decimal
from typing import Annotated

from pydantic import AfterValidator, Field, StringConstraints

MAX_RUPEES = Decimal("1e13")

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
ShortText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Notes = Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)]
Amount = Annotated[Decimal, Field(ge=0, le=MAX_RUPEES, max_digits=16, decimal_places=2)]
PositiveAmount = Annotated[Decimal, Field(gt=0, le=MAX_RUPEES, max_digits=16, decimal_places=2)]
ReturnPct = Annotated[Decimal, Field(ge=0, le=30, decimal_places=2)]


def _not_future(d: date) -> date:
    if d > date.today():
        raise ValueError("Date cannot be in the future")
    return d


def _plausible(d: date) -> date:
    if d.year < 1950:
        raise ValueError("Date must be in 1950 or later")
    return d


PastDate = Annotated[date, AfterValidator(_plausible), AfterValidator(_not_future)]
AnyDate = Annotated[date, AfterValidator(_plausible)]
