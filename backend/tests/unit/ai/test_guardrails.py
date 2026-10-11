from decimal import Decimal

import pytest

from app.modules.ai.domain.guardrails import grounded_set, numbers_in, scrub, ungrounded


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("mail me at a.b+c@example.co.in", "mail me at [email]"),
        ("PAN ABCDE1234F please", "PAN [PAN] please"),
        ("IFSC HDFC0001234", "IFSC [IFSC]"),
        ("aadhaar 1234 5678 9012", "aadhaar [ID number]"),
        ("card 4111-1111-1111-1111", "card [ID number]"),
        ("account 123456789012345", "account [account number]"),
        ("call +91 98765 43210", "call [phone]"),
        ("SIP 90000 60000", "SIP 90000 60000"),  # two amounts, not a phone number
        ("call 9876543210", "call [phone]"),
        ("call +91-9876543210", "call [phone]"),
    ],
)
def test_scrub_redacts_identifiers(text: str, expected: str) -> None:
    assert scrub(text) == expected


@pytest.mark.parametrize(
    "text",
    [
        "I have ₹1,50,000 in an FD",
        "My salary is 2500000 a year",
        "Should I invest 15000000 or 2.5 lakh?",
        "SIP of 25000 for 15 years at 12%",
        "FY 2026-27",
    ],
)
def test_scrub_keeps_amounts(text: str) -> None:
    assert scrub(text) == text


def test_numbers_in_walks_json() -> None:
    assert numbers_in({"a": "1,50,000.50", "b": [2, 3.5, True, None], "c": {"d": "x 12% y"}}) == {
        Decimal("150000.50"),
        Decimal(2),
        Decimal("3.5"),
        Decimal(12),
    }


def test_grounding_accepts_quoted_rounded_and_lakh_crore_forms() -> None:
    allowed = grounded_set([{"net_worth": "1234567.89", "rate": "12.345", "tax": "97500"}])
    for ok in ["₹12,34,567.89", "₹12,34,568", "12.3 lakh", "₹12.35 lakh", "0.12 crore", "12.35%", "97,500"]:
        assert ungrounded(ok, allowed) == [], ok
    assert ungrounded("you have 6 months and 3 goals", allowed) == []  # small counts read naturally
    assert ungrounded("save ₹45,000 a month to hit 15% returns", allowed) == ["45,000", "15"]
