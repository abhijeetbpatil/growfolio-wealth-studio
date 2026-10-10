import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.modules.marketplace.domain.enums import Category, RecommendationKind
from app.modules.wealth.schemas.common import Amount
from app.shared.types import HttpsUrl

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=160)]
ShortLabel = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]
TypeName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=100)]
LongText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=10_000)]
Description = Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)]


Links = Annotated[list[HttpsUrl], Field(max_length=10)]


# ---- Types ----------------------------------------------------------------------------------


class TypeCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: RecommendationKind
    name: TypeName
    description: Description | None = None
    is_active: bool = True


class TypeUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: RecommendationKind | None = None
    name: TypeName | None = None
    description: Description | None = None
    is_active: bool | None = None


class TypeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    kind: RecommendationKind
    name: str
    description: str | None
    is_active: bool


# ---- Recommendations ------------------------------------------------------------------------


class _Pricing(BaseModel):
    """Cross-field rules shared by create and (after merging with the stored row) update."""

    list_price: Amount
    price: Amount
    published_on: date
    expires_on: date

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        if self.price > self.list_price:
            raise ValueError("The offer price can't be more than the list price")
        if self.expires_on < self.published_on:
            raise ValueError("The expiry date can't be before the publish date")
        return self


class RecommendationCreate(_Pricing):
    model_config = ConfigDict(extra="forbid")

    type_id: uuid.UUID
    title: Title
    summary: LongText
    category: Category
    suggested_amount: Amount
    tenure: ShortLabel
    expected_return: ShortLabel
    is_active: bool = True
    instrument: Title
    research_notes: LongText
    links: Links = []


class RecommendationUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type_id: uuid.UUID | None = None
    title: Title | None = None
    summary: LongText | None = None
    category: Category | None = None
    suggested_amount: Amount | None = None
    tenure: ShortLabel | None = None
    expected_return: ShortLabel | None = None
    list_price: Amount | None = None
    price: Amount | None = None
    published_on: date | None = None
    expires_on: date | None = None
    is_active: bool | None = None
    instrument: Title | None = None
    research_notes: LongText | None = None
    links: Links | None = None


class RecommendationCard(BaseModel):
    """What anyone in the tenant sees before buying."""

    id: uuid.UUID
    type_id: uuid.UUID
    type_name: str
    kind: RecommendationKind
    title: str
    summary: str
    category: Category
    suggested_amount: Decimal
    tenure: str
    expected_return: str
    list_price: Decimal
    price: Decimal
    published_on: date
    expires_on: date
    purchased: bool
    in_cart: bool


class CardPage(BaseModel):
    items: list[RecommendationCard]
    total: int


class PremiumContent(BaseModel):
    instrument: str
    research_notes: str
    links: list[str]


class RecommendationDetail(RecommendationCard):
    expired: bool
    premium: PremiumContent | None
    """Only for buyers."""


class RecommendationAdmin(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    tenant_id: uuid.UUID
    type_id: uuid.UUID
    title: str
    summary: str
    category: Category
    suggested_amount: Decimal
    tenure: str
    expected_return: str
    list_price: Decimal
    price: Decimal
    published_on: date
    expires_on: date
    is_active: bool
    instrument: str
    research_notes: str
    links: list[str]
    updated_at: datetime


class RecommendationAdminPage(BaseModel):
    items: list[RecommendationAdmin]
    total: int
