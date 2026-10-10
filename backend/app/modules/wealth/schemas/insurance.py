import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.modules.wealth.domain.enums import PolicyType
from app.modules.wealth.domain.insurance import CoverStatus, RenewalStatus
from app.modules.wealth.schemas.common import Amount, AnyDate, Name, Notes, PositiveAmount

PolicyNumber = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]
Members = Annotated[int, Field(ge=1, le=20)]


class PolicyCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    policy_type: PolicyType
    insurer: Name
    plan_name: Name | None = None
    policy_number: PolicyNumber | None = None
    sum_insured: PositiveAmount
    annual_premium: Amount
    start_date: AnyDate
    end_date: AnyDate | None = None
    """Blank for cover that runs until cancelled."""
    members_covered: Members | None = None
    notes: Notes | None = None

    @model_validator(mode="after")
    def _dates(self) -> "PolicyCreate":
        if self.end_date is not None and self.end_date <= self.start_date:
            raise ValueError("End date must be after the start date")
        return self


class PolicyUpdate(BaseModel):
    """PATCH. The end-after-start rule is checked against the merged policy in the service."""

    model_config = ConfigDict(extra="forbid")

    policy_type: PolicyType | None = None
    insurer: Name | None = None
    plan_name: Name | None = None
    policy_number: PolicyNumber | None = None
    sum_insured: PositiveAmount | None = None
    annual_premium: Amount | None = None
    start_date: AnyDate | None = None
    end_date: AnyDate | None = None
    members_covered: Members | None = None
    notes: Notes | None = None


class PolicyOut(BaseModel):
    id: uuid.UUID
    policy_type: PolicyType
    insurer: str
    plan_name: str | None
    policy_number: str | None
    sum_insured: Decimal
    annual_premium: Decimal
    start_date: date
    end_date: date | None
    members_covered: int | None
    notes: str | None
    updated_at: datetime
    renewal_status: RenewalStatus
    days_to_renewal: int | None


class CoverOut(BaseModel):
    policy_type: PolicyType
    existing: Decimal
    recommended: Decimal | None
    gap: Decimal | None
    coverage_pct: Decimal | None
    status: CoverStatus
    basis: str


class InsuranceOut(BaseModel):
    annual_premium: Decimal
    """Total yearly premium across policies in force."""
    cover: list[CoverOut]
    policies: list[PolicyOut]
