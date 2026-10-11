"""Whether a person may use an AI feature right now, and what it costs them. Pure, so every tier and
limit is unit-tested; the application layer gathers the inputs."""

from dataclasses import dataclass
from decimal import Decimal
from typing import Literal

from app.modules.ai.domain.features import Feature
from app.platform.rbac import Permission

Reason = Literal["ai_off", "feature_off", "no_permission", "budget", "daily_limit", "top_up"]

MESSAGES: dict[Reason, str] = {
    "ai_off": "AI features are switched off right now.",
    "feature_off": "This AI feature is switched off right now.",
    "no_permission": "Your role doesn't include this AI feature.",
    "budget": "AI features have reached this month's limit. They'll be back next month.",
    "daily_limit": "You've reached today's limit for AI features. Try again tomorrow.",
    "top_up": "Add money to your wallet to use AI features.",
}


@dataclass(frozen=True, slots=True)
class Access:
    allowed: bool
    reason: Reason | None
    price: Decimal
    """What this person pays per successful use: the feature price, or 0 when unmetered."""


@dataclass(frozen=True, slots=True)
class Limits:
    ai_on: bool
    """A model key is configured and the kill switch is off."""
    feature_on: bool
    price: Decimal
    month_cost_usd: Decimal
    monthly_budget_usd: Decimal
    calls_today: int
    daily_limit: int


def decide(feature: Feature, permissions: frozenset[Permission], balance: Decimal, limits: Limits) -> Access:
    """Checks in order: the platform is on, the feature is on, the role allows it, the platform budget and
    the person's daily limit have room, and (unless unmetered) the wallet covers the price. The first
    failing check is the reason shown."""
    price = Decimal(0) if Permission.AI_UNMETERED in permissions else limits.price
    reason: Reason | None = None
    if not limits.ai_on:
        reason = "ai_off"
    elif not limits.feature_on:
        reason = "feature_off"
    elif feature.permission not in permissions:
        reason = "no_permission"
    elif limits.month_cost_usd >= limits.monthly_budget_usd:
        reason = "budget"
    elif limits.calls_today >= limits.daily_limit:
        reason = "daily_limit"
    elif balance < price:
        reason = "top_up"
    return Access(allowed=reason is None, reason=reason, price=price)
