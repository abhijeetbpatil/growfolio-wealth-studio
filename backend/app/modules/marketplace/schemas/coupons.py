import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints

from app.modules.wealth.schemas.common import PositiveAmount
from app.platform.identity.schemas import Email

# Normalised after the pattern check: StringConstraints matches the pattern before changing case.
Code = Annotated[
    str, StringConstraints(strip_whitespace=True, pattern=r"^[A-Za-z0-9_-]{3,30}$"), AfterValidator(str.upper)
]
Percent = Annotated[int, Field(ge=1, le=100)]
Emails = Annotated[list[Email], Field(min_length=1, max_length=500)]
Uses = Annotated[int, Field(ge=1, le=1_000_000)]
Description = Annotated[str, StringConstraints(strip_whitespace=True, max_length=255)]


class CouponCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: Code
    description: Description | None = None
    percent_off: Percent
    max_discount: PositiveAmount | None = None
    allowed_emails: Emails | None = None
    """Leave out to let anyone in the tenant use it."""
    max_uses: Uses | None = None
    expires_on: date
    is_active: bool = True


class CouponUpdate(BaseModel):
    """The code can't change: it may already be printed or shared."""

    model_config = ConfigDict(extra="forbid")

    description: Description | None = None
    percent_off: Percent | None = None
    max_discount: PositiveAmount | None = None
    allowed_emails: Emails | None = None
    max_uses: Uses | None = None
    expires_on: date | None = None
    is_active: bool | None = None


class CouponOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    description: str | None
    percent_off: int
    max_discount: Decimal | None
    allowed_emails: list[str] | None
    max_uses: int | None
    uses: int
    expires_on: date
    is_active: bool
    created_at: datetime


class CouponPage(BaseModel):
    items: list[CouponOut]
    total: int
