import uuid
from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict

from app.modules.wealth.domain.enums import ItemKind, NetWorthCategory
from app.modules.wealth.schemas.common import Amount, Name, Notes


class ItemCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category: NetWorthCategory
    name: Name
    amount: Amount
    notes: Notes | None = None


class ItemUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category: NetWorthCategory | None = None
    name: Name | None = None
    amount: Amount | None = None
    notes: Notes | None = None


class ItemOut(BaseModel):
    id: uuid.UUID
    kind: ItemKind
    category: NetWorthCategory
    name: str
    amount: Decimal
    notes: str | None
    updated_at: datetime


class CategoryTotal(BaseModel):
    category: NetWorthCategory
    kind: ItemKind
    amount: Decimal


class NetWorthOut(BaseModel):
    assets: Decimal
    liabilities: Decimal
    net_worth: Decimal
    debt_ratio_pct: Decimal | None
    portfolio_value: Decimal
    """Current value of tracked holdings, counted under investments. Not editable here."""
    breakdown: list[CategoryTotal]
    items: list[ItemOut]


class SnapshotOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    as_of: date
    assets: Decimal
    liabilities: Decimal
    net_worth: Decimal
