"""Every AI feature in the product: who may use it, which model tier it runs on, and its default price.
A feature is the unit of measurement too: usage, cost, outcomes and feedback are all reported per feature.
Admins change prices and switch features off at runtime (`ai_feature_settings`); these are the defaults."""

from decimal import Decimal
from typing import Literal, NamedTuple

from app.platform.rbac import Permission

Tier = Literal["fast", "smart"]
"""fast: the cheap model (AI_INSIGHTS_MODEL). smart: the stronger one (AI_COPILOT_MODEL)."""

Capability = Literal["insights", "ask", "explain", "whatif", "proactive", "draft", "help", "query"]
"""The reusable capability behind a feature (docs/ai-native-plan.md §1); stored as `ai_usage.purpose`."""


class Feature(NamedTuple):
    key: str
    label: str
    audience: Literal["user", "admin"]
    permission: Permission
    capability: Capability
    tier: Tier
    price: Decimal
    """Rupees per successful use, for anyone without `ai.unmetered`."""
    prompt_version: str
    """Bump when the instructions change, so quality can be compared across versions."""


EXPLAIN = {
    "net_worth": "Explain net worth",
    "portfolio": "Explain portfolio",
    "goal": "Explain a goal",
    "insurance": "Explain insurance cover",
    "tax": "Explain tax regimes",
    "calculator": "Explain a calculator result",
}
"""Explain (C1) is one feature per subject, so each page's use, quality and cost are reported apart."""

WHATIF = {
    "goal": "What-if for a goal",
    "tax": "What-if for tax",
    "calculator": "What-if for a calculator",
}
"""What-if (C3), likewise one feature per page."""

FEATURES: dict[str, Feature] = {
    f.key: f
    for f in [
        Feature(
            "copilot.chat",
            "Copilot answer",
            "user",
            Permission.AI_USE,
            "ask",
            "smart",
            Decimal("3.00"),
            "copilot-4",
        ),
        Feature(
            "insights.refresh",
            "AI insights",
            "user",
            Permission.AI_USE,
            "insights",
            "fast",
            Decimal("2.00"),
            "insights-1",
        ),
        *(
            Feature(
                f"explain.{subject}",
                label,
                "user",
                Permission.AI_USE,
                "explain",
                "fast",
                Decimal("1.00"),
                "explain-1",
            )
            for subject, label in EXPLAIN.items()
        ),
        *(
            Feature(
                f"whatif.{subject}",
                label,
                "user",
                Permission.AI_USE,
                "whatif",
                "fast",
                Decimal("2.00"),
                "whatif-1",
            )
            for subject, label in WHATIF.items()
        ),
        # Free, like the help bot, but it still counts towards the daily limit and the monthly budget.
        Feature(
            "digest.weekly",
            "Weekly digest",
            "user",
            Permission.AI_USE,
            "proactive",
            "fast",
            Decimal("0.00"),
            "digest-1",
        ),
        Feature(
            "help.answer",
            "Help answer",
            "user",
            Permission.AI_USE,
            "help",
            "fast",
            Decimal("0.00"),
            "help-1",
        ),
        Feature(
            "calculators.route",
            "Find a calculator",
            "user",
            Permission.AI_USE,
            "ask",
            "fast",
            Decimal("1.00"),
            "route-1",
        ),
        Feature(
            "admin.blog.draft",
            "Blog post draft",
            "admin",
            Permission.AI_CONTENT_DRAFT,
            "draft",
            "smart",
            Decimal("5.00"),
            "blog-draft-1",
        ),
        Feature(
            "admin.pick.draft",
            "Smart Pick write-up",
            "admin",
            Permission.AI_PICKS_DRAFT,
            "draft",
            "smart",
            Decimal("5.00"),
            "pick-draft-1",
        ),
        Feature(
            "admin.faq.suggest",
            "FAQ suggestions",
            "admin",
            Permission.AI_CONTENT_DRAFT,
            "draft",
            "smart",
            Decimal("5.00"),
            "faq-suggest-1",
        ),
        Feature(
            "admin.audit.search",
            "Audit search",
            "admin",
            Permission.AI_AUDIT_SEARCH,
            "query",
            "fast",
            Decimal("1.00"),
            "audit-search-1",
        ),
        Feature(
            "admin.sales.ask",
            "Sales questions",
            "admin",
            Permission.AI_SALES_ASK,
            "query",
            "smart",
            Decimal("3.00"),
            "sales-ask-1",
        ),
    ]
}
