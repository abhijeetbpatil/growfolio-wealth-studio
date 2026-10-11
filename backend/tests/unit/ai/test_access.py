from dataclasses import replace
from decimal import Decimal

import pytest

from app.modules.ai.domain.access import MESSAGES, Limits, decide
from app.modules.ai.domain.features import FEATURES
from app.platform.rbac import DEFAULT_PERMISSIONS, Permission, Role

CHAT = FEATURES["copilot.chat"]
BLOG = FEATURES["admin.blog.draft"]
MEMBER = frozenset(DEFAULT_PERMISSIONS[Role.USER])
ADMIN = frozenset(DEFAULT_PERMISSIONS[Role.TENANT_ADMIN])
OPEN = Limits(
    ai_on=True,
    feature_on=True,
    price=Decimal(3),
    month_cost_usd=Decimal(0),
    monthly_budget_usd=Decimal(20),
    calls_today=0,
    daily_limit=50,
)


def test_every_reason_has_a_message_and_every_feature_a_known_permission() -> None:
    assert set(MESSAGES) == {"ai_off", "feature_off", "no_permission", "budget", "daily_limit", "top_up"}
    assert all(f.permission in Permission for f in FEATURES.values())
    # Free features (the help bot and the weekly digest) still count towards the daily limit and the budget.
    assert all(f.price >= 0 for f in FEATURES.values())
    assert {k for k, f in FEATURES.items() if f.price == 0} == {"digest.weekly", "help.answer"}


def test_the_four_tiers() -> None:
    # A member without money sees the feature but must top up; with money they pay the price.
    assert decide(CHAT, MEMBER, Decimal(0), OPEN).reason == "top_up"
    a = decide(CHAT, MEMBER, Decimal(3), OPEN)
    assert (a.allowed, a.price) == (True, Decimal(3))
    # Admins hold ai.unmetered: always allowed, never charged.
    a = decide(CHAT, ADMIN, Decimal(0), OPEN)
    assert (a.allowed, a.price) == (True, Decimal(0))
    # Admin features need their own key, whatever the balance.
    assert decide(BLOG, MEMBER, Decimal(1000), OPEN).reason == "no_permission"
    assert decide(BLOG, ADMIN, Decimal(0), OPEN).allowed


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        ({"ai_on": False}, "ai_off"),
        ({"feature_on": False}, "feature_off"),
        ({"month_cost_usd": Decimal(20)}, "budget"),
        ({"calls_today": 50}, "daily_limit"),
    ],
)
def test_platform_limits_apply_to_admins_too(change: dict[str, object], reason: str) -> None:
    assert decide(CHAT, ADMIN, Decimal(0), replace(OPEN, **change)).reason == reason  # type: ignore[arg-type]


def test_first_failing_check_wins() -> None:
    assert decide(BLOG, MEMBER, Decimal(0), replace(OPEN, ai_on=False)).reason == "ai_off"
    assert decide(CHAT, MEMBER, Decimal(0), replace(OPEN, calls_today=50)).reason == "daily_limit"
