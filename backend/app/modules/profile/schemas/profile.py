import uuid
from datetime import date
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, computed_field

from app.modules.profile.domain.enums import (
    EmployerType,
    EmploymentType,
    Gender,
    InvestmentStyle,
    MaritalStatus,
    RiskAppetite,
)

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Amount = Annotated[Decimal, Field(ge=0, max_digits=16, decimal_places=2)]


class ProfileFields(BaseModel):
    phone: Annotated[str, StringConstraints(pattern=r"^\+?[0-9 ()-]{7,20}$")] | None = None
    avatar_url: Annotated[str, StringConstraints(max_length=500, pattern=r"^https://\S+$")] | None = None
    birth_year: Annotated[int, Field(ge=1900)] | None = None
    gender: Gender | None = None
    marital_status: MaritalStatus | None = None
    dependents: Annotated[int, Field(ge=0, le=20)] | None = None
    city: Text | None = None
    state: Text | None = None
    country: Text | None = None
    pincode: Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9 -]{3,12}$")] | None = None
    preferred_language: Annotated[str, StringConstraints(pattern=r"^[a-z]{2}(-[A-Z]{2})?$")] | None = None
    employment_type: EmploymentType | None = None
    employer_type: EmployerType | None = None
    industry: Text | None = None
    monthly_income: Amount | None = None
    monthly_expenses: Amount | None = None
    risk_appetite: RiskAppetite | None = None
    investment_style: InvestmentStyle | None = None


class ProfileUpdate(ProfileFields):
    """PATCH semantics: only fields present in the body change; null clears an optional field."""

    first_name: Text | None = None
    last_name: Text | None = None


class ProfileOut(ProfileFields):
    model_config = ConfigDict(from_attributes=True)

    user_id: uuid.UUID
    email: str
    first_name: str
    last_name: str

    @computed_field  # type: ignore[prop-decorator]
    @property
    def age(self) -> int | None:
        return date.today().year - self.birth_year if self.birth_year else None

    @computed_field  # type: ignore[prop-decorator]
    @property
    def monthly_surplus(self) -> Decimal | None:
        if self.monthly_income is None or self.monthly_expenses is None:
            return None
        return self.monthly_income - self.monthly_expenses

    @computed_field  # type: ignore[prop-decorator]
    @property
    def completion_pct(self) -> int:
        """Share of profile fields filled in; drives the "complete your profile" nudge."""
        values = [getattr(self, f) for f in ProfileFields.model_fields]
        return round(100 * sum(v is not None for v in values) / len(values))
