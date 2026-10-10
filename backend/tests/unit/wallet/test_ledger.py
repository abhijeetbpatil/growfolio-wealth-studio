from decimal import Decimal as D

import pytest

from app.modules.wallet.domain.ledger import EntryKind, LedgerError, movement, new_reference


def test_credit_debit_and_purchase_move_the_balance() -> None:
    assert movement(EntryKind.CREDIT, D("500.50"), D("100")) == (D("500.50"), D("600.50"))
    assert movement(EntryKind.DEBIT, D("100"), D("100")).balance_after == D("0")
    assert movement(EntryKind.PURCHASE, D("40"), D("100")) == (D("-40"), D("60"))


def test_adjustment_records_the_difference_not_an_overwrite() -> None:
    up = movement(EntryKind.ADJUSTMENT, D("1000"), D("250"))
    assert (up.amount, up.balance_after) == (D("750"), D("1000"))
    down = movement(EntryKind.ADJUSTMENT, D("0"), D("250"))
    assert (down.amount, down.balance_after) == (D("-250"), D("0"))


@pytest.mark.parametrize(
    ("kind", "value", "balance", "message"),
    [
        (EntryKind.DEBIT, D("100.01"), D("100"), "Not enough balance"),
        (EntryKind.PURCHASE, D("1"), D("0"), "Not enough balance"),
        (EntryKind.CREDIT, D("0"), D("10"), "more than zero"),
        (EntryKind.CREDIT, D("-5"), D("10"), "cannot be negative"),
        (EntryKind.ADJUSTMENT, D("10"), D("10"), "already at that figure"),
        (EntryKind.ADJUSTMENT, D("-1"), D("10"), "cannot be negative"),
    ],
)
def test_refused_movements(kind: EntryKind, value: D, balance: D, message: str) -> None:
    with pytest.raises(LedgerError, match=message):
        movement(kind, value, balance)


def test_references_are_short_and_unambiguous() -> None:
    refs = {new_reference() for _ in range(500)}
    assert len(refs) == 500
    assert all(len(r) == 8 and not set(r) & set("01OIL") for r in refs)
