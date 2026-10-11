"""AI endpoints with the model mocked through LiteLLM's mock_response: the full Agno and LiteLLM path runs,
nothing leaves the machine."""

import asyncio
import inspect
import json
import uuid
from decimal import Decimal
from unittest.mock import MagicMock

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AIInsight, AIUsage, AuditLog, ChatMessage, User, WalletEntry
from app.modules.ai.application import copilot, insights
from app.platform.deps import CurrentUser, as_current
from app.platform.rbac import Role
from tests.helpers import auth, fund, login
from tests.integration.ai.conftest import Mock


async def _current(session: AsyncSession, u: User) -> CurrentUser:
    return await as_current(session, u)


# ---- Status and auth ------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", "/api/v1/ai/status"),
        ("GET", "/api/v1/ai/insights"),
        ("POST", "/api/v1/ai/insights/refresh"),
        ("POST", "/api/v1/ai/copilot"),
        ("GET", "/api/v1/ai/conversations"),
        ("GET", "/api/v1/ai/access"),
        ("POST", "/api/v1/ai/events"),
        ("GET", "/api/v1/admin/ai/operations"),
        ("PUT", "/api/v1/admin/ai/settings"),
    ],
)
async def test_ai_endpoints_require_auth(client: AsyncClient, method: str, path: str) -> None:
    assert (await client.request(method, path, json={"message": "hi"})).status_code == 401


async def test_without_a_key_insights_fall_back_to_rules_and_copilot_says_so(
    client: AsyncClient,
    make_user,  # type: ignore[no-untyped-def]
    queued: MagicMock,
) -> None:
    await make_user("nokey@example.com")
    h = auth(await login(client, "nokey@example.com"))
    assert (await client.get("/api/v1/ai/status", headers=h)).json()["enabled"] is False

    r = await client.get("/api/v1/ai/insights", headers=h)
    assert r.status_code == 200, r.text
    body = r.json()
    assert (body["source"], body["ai_enabled"], body["refreshing"], body["stale"]) == (
        "rules",
        False,
        False,
        False,
    )
    assert "isn't investment" in body["disclaimer"]
    assert {i["action"] for i in body["items"]} <= {"profile", "portfolio", "goals", "insurance", "net_worth"}
    queued.assert_not_called()

    r = await client.post("/api/v1/ai/insights/refresh", headers=h)
    assert (r.status_code, r.json()["error"]["code"]) == (503, "ai_unavailable")
    r = await client.post("/api/v1/ai/copilot", headers=h, json={"message": "How am I doing?"})
    assert (r.status_code, r.json()["error"]["code"]) == (503, "ai_unavailable")


# ---- Insights -------------------------------------------------------------------------------


async def test_insights_rules_follow_the_figures(client: AsyncClient, make_user, queued: MagicMock) -> None:  # type: ignore[no-untyped-def]
    await make_user("rules@example.com")
    h = auth(await login(client, "rules@example.com"))
    first = (await client.get("/api/v1/ai/insights", headers=h)).json()
    assert "Add your monthly income and expenses" in [i["title"] for i in first["items"]]

    await client.patch(
        "/api/v1/profile", headers=h, json={"monthly_income": "100000", "monthly_expenses": "95000"}
    )
    again = (await client.get("/api/v1/ai/insights", headers=h)).json()
    assert "You save 5% of your income" in [i["title"] for i in again["items"]]
    assert again["stale"] is False


async def test_unmetered_admins_get_ai_insights_on_first_view(
    client: AsyncClient,
    make_user,  # type: ignore[no-untyped-def]
    queued: MagicMock,
    ai_on: Mock,
) -> None:
    admin = await make_user("ta@example.com", Role.TENANT_ADMIN)
    await make_user("member@example.com")
    r = await client.get("/api/v1/ai/insights", headers=auth(await login(client, "ta@example.com")))
    assert (r.json()["source"], r.json()["refreshing"]) == ("rules", True)
    queued.assert_called_once_with(str(admin.id))
    # A member's first view stays rule-based: they choose (and pay) when to get an AI version.
    r = await client.get("/api/v1/ai/insights", headers=auth(await login(client, "member@example.com")))
    assert r.json()["refreshing"] is False
    assert queued.call_count == 1


async def test_ai_insights_are_generated_grounded_and_charged(
    client: AsyncClient,
    session: AsyncSession,
    make_user,  # type: ignore[no-untyped-def]
    queued: MagicMock,
    ai_on: Mock,
) -> None:
    user = await make_user("ai@example.com")
    h = auth(await login(client, "ai@example.com"))
    await client.patch(
        "/api/v1/profile", headers=h, json={"monthly_income": "100000", "monthly_expenses": "95000"}
    )
    r = await client.post("/api/v1/ai/insights/refresh", headers=h)
    assert (r.status_code, r.json()["error"]["code"]) == (402, "ai_top_up")
    await fund(session, user, 10)
    r = await client.post("/api/v1/ai/insights/refresh", headers=h)
    assert (r.status_code, r.json()["refreshing"]) == (202, True)
    queued.assert_called_once_with(str(user.id))

    ai_on(
        {
            "headline": "You save 5% of your income, so there's little room for surprises.",
            "summary": "Your spending takes most of your income. Building savings comes first.",
            "items": [
                {
                    "area": "cash_flow",
                    "tone": "act",
                    "title": "Lift your savings rate towards 20%",
                    "detail": "You save 5% today; trimming spending would free money for goals.",
                },
                {
                    "area": "investments",
                    "tone": "watch",
                    "title": "Invest ₹73,500 a month",  # not in the user's figures: dropped
                    "detail": "That would build wealth.",
                },
            ],
        }
    )
    await insights.refresh(session, await _current(session, user))

    r = (await client.get("/api/v1/ai/insights", headers=h)).json()
    assert (r["source"], r["refreshing"], r["stale"]) == ("ai", False, False)
    assert r["headline"].startswith("You save 5%")
    assert [i["title"] for i in r["items"]] == ["Lift your savings rate towards 20%"]
    assert r["items"][0]["action"] == "profile"

    usage = (await session.scalars(select(AIUsage).where(AIUsage.user_id == user.id))).all()
    assert [(u.feature, u.purpose, u.ok, u.model, u.charge_inr) for u in usage] == [
        ("insights.refresh", "insights", True, "openai/gpt-4o-mini", Decimal(2))
    ]
    assert usage[0].input_tokens > 0 and usage[0].cost_usd > 0 and usage[0].prompt_version == "insights-1"
    entry = await session.scalar(select(WalletEntry).where(WalletEntry.kind == "ai_usage"))
    assert entry is not None and (entry.amount, entry.balance_after) == (Decimal(-2), Decimal(8))
    log = await session.scalar(select(AuditLog).where(AuditLog.action == "ai.insights.generated"))
    assert log is not None and log.data == {
        "source": "ai",
        "model": "openai/gpt-4o-mini",
        "items": 1,
        "dropped": 1,
    }

    # Figures change: the AI version is kept but marked stale until refreshed.
    await client.patch("/api/v1/profile", headers=h, json={"monthly_expenses": "50000"})
    r = (await client.get("/api/v1/ai/insights", headers=h)).json()
    assert (r["source"], r["stale"]) == ("ai", True)

    r = await client.post("/api/v1/ai/insights/refresh", headers=h)
    assert (r.status_code, r.json()["refreshing"]) == (202, True)
    assert queued.call_count == 2
    # A second click while one is running doesn't queue another.
    await client.post("/api/v1/ai/insights/refresh", headers=h)
    assert queued.call_count == 2


async def test_insights_with_nothing_grounded_are_free(
    session: AsyncSession,
    make_user,  # type: ignore[no-untyped-def]
    ai_on: Mock,
) -> None:
    user = await make_user("free@example.com")
    await fund(session, user, 10)
    ai_on(
        {
            "headline": "Fine.",
            "summary": "Fine.",
            "items": [{"area": "cash_flow", "tone": "watch", "title": "Save ₹98,765", "detail": "x"}],
        }
    )
    await insights.refresh(session, await _current(session, user))
    row = await session.scalar(select(AIInsight).where(AIInsight.user_id == user.id))
    assert row is not None and row.source == "rules"
    usage = await session.scalar(select(AIUsage).where(AIUsage.user_id == user.id))
    assert usage is not None and usage.ok and usage.charge_inr == 0
    assert await session.scalar(select(WalletEntry).where(WalletEntry.kind == "ai_usage")) is None


async def test_model_failure_falls_back_to_rules_and_is_still_metered(
    client: AsyncClient,
    session: AsyncSession,
    make_user,  # type: ignore[no-untyped-def]
    queued: MagicMock,
    ai_on: Mock,
) -> None:
    user = await make_user("down@example.com", Role.TENANT_ADMIN)
    ai_on("litellm.RateLimitError")
    await insights.refresh(session, await _current(session, user))
    row = await session.scalar(select(AIInsight).where(AIInsight.user_id == user.id))
    assert row is not None and row.source == "rules" and row.refresh_requested_at is None
    usage = await session.scalar(select(AIUsage).where(AIUsage.user_id == user.id))
    assert usage is not None and (usage.ok, usage.error_code, usage.charge_inr) == (False, "run_failed", 0)


# ---- Copilot --------------------------------------------------------------------------------


async def test_copilot_conversation_flow(
    client: AsyncClient,
    session: AsyncSession,
    make_user,  # type: ignore[no-untyped-def]
    ai_on: Mock,
) -> None:
    await fund(session, await make_user("chat@example.com"), 100)
    await fund(session, await make_user("snoop@example.com"), 100)
    h = auth(await login(client, "chat@example.com"))
    snoop = auth(await login(client, "snoop@example.com"))

    ai_on({"answer": "Your net worth is ₹12,345 right now.", "follow_ups": ["How can I grow it?"]})
    r = await client.post(
        "/api/v1/ai/copilot",
        headers=h,
        json={"message": "I'm me@example.com, PAN ABCDE1234F. What's my net worth?"},
    )
    assert r.status_code == 200, r.text
    out = r.json()
    cid = out["conversation"]["id"]
    # Identifiers never reach the model or the database.
    assert out["question"]["content"] == "I'm [email], PAN [PAN]. What's my net worth?"
    assert out["conversation"]["title"] == out["question"]["content"]
    assert out["answer"]["follow_ups"] == ["How can I grow it?"]
    # The mocked model looked nothing up, so its figure can't be traced to the user's data.
    assert out["answer"]["unverified"] == ["12,345"]
    assert "isn't investment" in out["disclaimer"]
    assert out["charged_inr"] == "3.00" and out["answer"]["usage_id"]

    ai_on({"answer": "Start with an emergency fund.", "follow_ups": []})
    r = await client.post(
        "/api/v1/ai/copilot", headers=h, json={"message": "And next?", "conversation_id": cid}
    )
    assert r.status_code == 200 and r.json()["answer"]["unverified"] == []

    convs = (await client.get("/api/v1/ai/conversations", headers=h)).json()
    assert [c["id"] for c in convs] == [cid]
    detail = (await client.get(f"/api/v1/ai/conversations/{cid}", headers=h)).json()
    assert [m["role"] for m in detail["messages"]] == ["user", "assistant", "user", "assistant"]

    # Another user can't read, continue or delete it.
    assert (await client.get("/api/v1/ai/conversations", headers=snoop)).json() == []
    assert (await client.get(f"/api/v1/ai/conversations/{cid}", headers=snoop)).status_code == 404
    r = await client.post("/api/v1/ai/copilot", headers=snoop, json={"message": "hi", "conversation_id": cid})
    assert r.status_code == 404
    assert (await client.delete(f"/api/v1/ai/conversations/{cid}", headers=snoop)).status_code == 404

    assert (await client.delete(f"/api/v1/ai/conversations/{cid}", headers=h)).status_code == 204
    assert (
        await session.scalars(select(ChatMessage).where(ChatMessage.conversation_id == uuid.UUID(cid)))
    ).all() == []
    actions = (await session.scalars(select(AuditLog.action).where(AuditLog.action.like("ai.%")))).all()
    assert sorted(actions) == ["ai.conversation.deleted", "ai.copilot.answered", "ai.copilot.answered"]


async def test_copilot_validation(client: AsyncClient, make_user, ai_on: Mock) -> None:  # type: ignore[no-untyped-def]
    await make_user("val@example.com")
    h = auth(await login(client, "val@example.com"))
    for body in ({"message": ""}, {"message": "x" * 2001}, {"message": "hi", "user_id": str(uuid.uuid4())}):
        assert (await client.post("/api/v1/ai/copilot", headers=h, json=body)).status_code == 422


async def test_copilot_tools_are_bound_to_the_requesting_user(
    client: AsyncClient,
    session: AsyncSession,
    make_user,  # type: ignore[no-untyped-def]
) -> None:
    alice = await make_user("alice@example.com")
    await make_user("bob@example.com")
    bob_h = auth(await login(client, "bob@example.com"))
    await client.post(
        "/api/v1/net-worth/items",
        headers=bob_h,
        json={"category": "cash", "name": "Bob's bank", "amount": "999999"},
    )

    tools = {t.__name__: t for t in copilot.tools_for(session, await _current(session, alice))}
    # Release gate: lookups, and propose tools that only draft a change for the person to confirm.
    # Nothing moves money, deletes or changes roles; a new tool is added here deliberately.
    assert set(tools) == {
        "get_financial_overview",
        "get_net_worth",
        "get_portfolio",
        "get_goals",
        "get_insurance",
        "get_tax_plan",
        "list_calculators",
        "run_calculator",
        "compare_scenario",
        "propose_new_goal",
        "propose_goal_change",
        "propose_new_net_worth_item",
        "propose_net_worth_item_change",
        "propose_new_holding",
        "propose_holding_change",
        "propose_saved_plan",
        "propose_tax_plan",
    }
    assert not any(w in name for name in tools for w in ("delete", "remove", "pay", "buy", "role", "profile"))
    # No tool can be pointed at another user: records are looked up by id within the person's own.
    for t in tools.values():
        assert not {"user_id", "tenant_id", "email"} & set(inspect.signature(t).parameters)

    # Agno runs tool calls concurrently; the shared session must survive it.
    nw, overview, pf = await asyncio.gather(
        tools["get_net_worth"](), tools["get_financial_overview"](), tools["get_portfolio"]()
    )
    assert json.loads(nw)["items"] == [] and "999999" not in nw + overview + pf
    assert "alice@example.com" not in overview and "Test" not in json.loads(overview)

    assert json.loads(await tools["get_tax_plan"]("1999-00"))["error"].startswith("Tax rules for FY 1999-00")
    sip = json.loads(tools["run_calculator"]("sip", {"monthly_investment": 10000, "years": 10}))
    assert sip["results"] and "error" not in sip
    bad = json.loads(tools["run_calculator"]("sip", {"years": -1}))
    assert bad["error"] == "invalid inputs" and bad["problems"]
    assert "Unknown calculator" in json.loads(tools["run_calculator"]("nope", {}))["error"]
    assert any(c["key"] == "sip" for c in json.loads(tools["list_calculators"]()))
