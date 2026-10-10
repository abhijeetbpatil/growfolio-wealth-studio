import uuid
from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, StringConstraints

from app.modules.wealth.schemas.common import Amount

Reason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=255)]


class WalletSummary(BaseModel):
    balance: Decimal
    total_credits: Decimal
    total_debits: Decimal
    entry_count: int


class EntryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    reference: str
    kind: str
    amount: Decimal
    """Signed: positive adds to the balance."""
    balance_after: Decimal
    description: str
    created_at: datetime


class EntryPage(BaseModel):
    items: list[EntryOut]
    total: int


class AdminEntryCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["credit", "debit", "adjustment"]
    amount: Amount
    """For an adjustment, the balance the wallet should end at."""
    reason: Reason


class WalletRow(BaseModel):
    user_id: uuid.UUID
    email: str
    first_name: str
    last_name: str
    balance: Decimal
    updated_at: datetime | None
    """Last movement; None if the user has never had a wallet entry."""


class WalletPage(BaseModel):
    items: list[WalletRow]
    total: int


class AdminWalletDetail(BaseModel):
    wallet: WalletRow
    summary: WalletSummary


class AdminSummary(BaseModel):
    total_balance: Decimal
    funded_wallets: int
    entry_count: int
    total_credits: Decimal
    total_debits: Decimal
