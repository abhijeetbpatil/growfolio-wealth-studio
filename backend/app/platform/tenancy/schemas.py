import uuid
from datetime import datetime
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, StringConstraints

from app.platform.identity.schemas import Email
from app.shared.types import HttpsUrl

Slug = Annotated[
    str,
    StringConstraints(strip_whitespace=True, pattern=r"^[A-Za-z0-9](?:[A-Za-z0-9-]{1,61}[A-Za-z0-9])$"),
    AfterValidator(str.lower),
]
Text100 = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Text255 = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]
Phone = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^\+?[0-9 ()-]{6,20}$")]
PostalCode = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=20)]
Description = Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)]


class TenantCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    slug: Slug
    name: Text255
    logo_url: HttpsUrl | None = None
    description: Description | None = None
    theme_name: Text100 | None = None
    owner_first_name: Text100
    owner_last_name: Text100
    owner_email: Email
    owner_phone: Phone | None = None
    address_line1: Text255
    address_line2: Text255 | None = None
    city: Text100
    state: Text100
    country: Text100
    postal_code: PostalCode


class TenantUpdate(BaseModel):
    """The slug can't change: it identifies the tenant in URLs and config."""

    model_config = ConfigDict(extra="forbid")

    name: Text255 | None = None
    logo_url: HttpsUrl | None = None
    description: Description | None = None
    theme_name: Text100 | None = None
    owner_first_name: Text100 | None = None
    owner_last_name: Text100 | None = None
    owner_email: Email | None = None
    owner_phone: Phone | None = None
    address_line1: Text255 | None = None
    address_line2: Text255 | None = None
    city: Text100 | None = None
    state: Text100 | None = None
    country: Text100 | None = None
    postal_code: PostalCode | None = None


class ActiveUpdate(BaseModel):
    is_active: bool


class TenantOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    slug: str
    name: str
    logo_url: str | None
    description: str | None
    theme_name: str | None
    owner_first_name: str
    owner_last_name: str
    owner_email: str
    owner_phone: str | None
    address_line1: str
    address_line2: str | None
    city: str
    state: str
    country: str
    postal_code: str
    is_active: bool
    created_at: datetime


class TenantRow(TenantOut):
    user_count: int
    is_default: bool


class TenantPage(BaseModel):
    items: list[TenantRow]
    total: int
