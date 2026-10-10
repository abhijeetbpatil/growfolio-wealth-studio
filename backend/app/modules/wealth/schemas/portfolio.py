import uuid
from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict

from app.modules.wealth.domain.enums import AssetType
from app.modules.wealth.domain.portfolio import Tone
from app.modules.wealth.schemas.common import Amount, Name, Notes, PastDate, ShortText


class HoldingCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    asset_type: AssetType
    name: Name
    amount_invested: Amount
    current_value: Amount
    purchase_date: PastDate
    platform: ShortText | None = None
    notes: Notes | None = None


class HoldingUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    asset_type: AssetType | None = None
    name: Name | None = None
    amount_invested: Amount | None = None
    current_value: Amount | None = None
    purchase_date: PastDate | None = None
    platform: ShortText | None = None
    notes: Notes | None = None


class HoldingOut(BaseModel):
    id: uuid.UUID
    asset_type: AssetType
    name: str
    amount_invested: Decimal
    current_value: Decimal
    purchase_date: date
    platform: str | None
    notes: str | None
    gain: Decimal
    gain_pct: Decimal | None
    cagr_pct: Decimal | None
    """Annualised return; only once the holding is a year old."""
    days_held: int
    updated_at: datetime


class AllocationOut(BaseModel):
    asset_type: AssetType
    value: Decimal
    pct: Decimal
    count: int


class InsightOut(BaseModel):
    key: str
    tone: Tone
    title: str
    message: str


class PortfolioOut(BaseModel):
    invested: Decimal
    current_value: Decimal
    gain: Decimal
    gain_pct: Decimal | None
    xirr_pct: Decimal | None
    """Money-weighted annual return across all holdings; only once the oldest is a year old."""
    equity_pct: Decimal | None
    allocation: list[AllocationOut]
    insights: list[InsightOut]
    holdings: list[HoldingOut]
