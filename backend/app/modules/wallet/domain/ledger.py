"""Wallet ledger rules. Pure: no I/O, so every money movement is unit-testable.

The ledger is append-only. Each entry carries a signed amount and the balance after it, so the
balance at any point is both the running total and the sum of entries up to it."""

import secrets
from decimal import Decimal
from enum import StrEnum
from typing import NamedTuple


class EntryKind(StrEnum):
    CREDIT = "credit"  # admin adds money
    DEBIT = "debit"  # admin takes money out
    ADJUSTMENT = "adjustment"  # admin corrects the balance to a stated figure
    PURCHASE = "purchase"  # checkout
    AI_USAGE = "ai_usage"  # a paid AI feature, charged after a successful answer


ADMIN_KINDS = frozenset({EntryKind.CREDIT, EntryKind.DEBIT, EntryKind.ADJUSTMENT})

# No 0/O or 1/I/L: references get read out over the phone.
_ALPHABET = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"
REFERENCE_LENGTH = 8


def new_reference() -> str:
    """An 8-character, human-readable id (31^8 ≈ 850 billion). Uniqueness is enforced by the DB."""
    return "".join(secrets.choice(_ALPHABET) for _ in range(REFERENCE_LENGTH))


class LedgerError(ValueError):
    """A movement the ledger refuses. The message is safe to show the user."""


class Overdraft(LedgerError):
    pass


class Movement(NamedTuple):
    amount: Decimal  # signed: + adds to the balance, - takes from it
    balance_after: Decimal


def movement(kind: EntryKind, value: Decimal, balance: Decimal) -> Movement:
    """How an entry changes the balance. `value` is the amount for credits, debits and purchases, and the
    target balance for adjustments. Raises LedgerError for a no-op or an overdraft."""
    if value < 0:
        raise LedgerError("Amount cannot be negative")
    if kind == EntryKind.ADJUSTMENT:
        amount = value - balance
        if amount == 0:
            raise LedgerError("The balance is already at that figure")
    elif value == 0:
        raise LedgerError("Amount must be more than zero")
    elif kind == EntryKind.CREDIT:
        amount = value
    else:
        amount = -value
    after = balance + amount
    if after < 0:
        raise Overdraft("Not enough balance in the wallet")
    return Movement(amount=amount, balance_after=after)
