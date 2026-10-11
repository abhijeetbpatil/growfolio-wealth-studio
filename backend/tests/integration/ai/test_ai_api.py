"""AI endpoints with the model mocked through LiteLLM's mock_response: the full Agno and LiteLLM path runs,
nothing leaves the machine."""

import asyncio
import inspect
import json
import uuid
from collections.abc import Callable
from typing import Any
from unittest.mock import MagicMock

import pytest
from agno.models.litellm import LiteLLM
from httpx import AsyncClient
from pydantic import SecretStr
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models import AIInsight, AIUsage, AuditLog, ChatMessage, User
from app.modules.ai.application import copilot, insights
from app.modules.ai.infrastructure import gateway
from app.platform.deps import CurrentUser
from app.platform.rbac import Role
from tests.helpers import auth, login

Mock = Callable[[Any], None]


def _current(u: User) -> CurrentUser:
    return CurrentUser(id=u.id, tenant_id=u.tenant_id, role=u.role, email=u.email)


@pytest.fixture
def queued(monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    from app.worker import tasks

    mock = MagicMock()
    monkeypatch.setattr(tasks.refresh_insights, "delay", mock)
    return mock


@pytest.fixture
def ai_on(monkeypatch: pytest.MonkeyPatch) -> Mock:
    """Turns AI on and sets what the 'model' replies: a dict (JSON), or a LiteLLM mock error string."""
    monkeypatch.setattr(get_settings(), "openai_api_key", SecretStr("sk-test"))
    reply: dict[str, Any] = {}

    def model_for(_: str) -> LiteLLM:
        r = reply["value"]
        return LiteLLM(
            id="openai/gpt-4o-mini",
            api_key="sk-test",
            request_params={"mock_response": r if isinstance(r, str) else json.dumps(r)},
        )

    monkeypatch.setattr(gateway, "model_for", model_for)
    return lambda value: reply.update(value=value)


# ---- Status and auth ------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", "/api/v1/ai/status"),
        ("GET", "/api/v1/ai/insights"),
        ("POST", "/api/v1/ai/insights/refresh"),
        ("POST", "/api/v1/ai/copilot"),
        ("GET", "/api/v1/ai/conversations"),
        ("GET", "/api/v1/admin/ai/usage"),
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


async def test_ai_insights_are_queued_generated_grounded_and_metered(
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

    # First view: rule-based now, AI version queued.
    r = (await client.get("/api/v1/ai/insights", headers=h)).json()
    assert (r["source"], r["refreshing"]) == ("rules", True)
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
    await insights.refresh(session, _current(user))

    r = (await client.get("/api/v1/ai/insights", headers=h)).json()
    assert (r["source"], r["refreshing"], r["stale"]) == ("ai", False, False)
    assert r["headline"].startswith("You save 5%")
    assert [i["title"] for i in r["items"]] == ["Lift your savings rate towards 20%"]
    assert r["items"][0]["action"] == "profile"

    usage = (await session.scalars(select(AIUsage).where(AIUsage.user_id == user.id))).all()
    assert [(u.purpose, u.ok, u.model) for u in usage] == [("insights", True, "openai/gpt-4o-mini")]
    assert usage[0].input_tokens > 0 and usage[0].cost_usd > 0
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


async def test_model_failure_falls_back_to_rules_and_is_still_metered(
    client: AsyncClient,
    session: AsyncSession,
    make_user,  # type: ignore[no-untyped-def]
    queued: MagicMock,
    ai_on: Mock,
) -> None:
    user = await make_user("down@example.com")
    ai_on("litellm.RateLimitError")
    await insights.refresh(session, _current(user))
    row = await session.scalar(select(AIInsight).where(AIInsight.user_id == user.id))
    assert row is not None and row.source == "rules" and row.refresh_requested_at is None
    usage = await session.scalar(select(AIUsage).where(AIUsage.user_id == user.id))
    assert usage is not None and (usage.ok, usage.error_code) == (False, "run_failed")


# ---- Copilot --------------------------------------------------------------------------------


async def test_copilot_conversation_flow(
    client: AsyncClient,
    session: AsyncSession,
    make_user,  # type: ignore[no-untyped-def]
    ai_on: Mock,
) -> None:
    await make_user("chat@example.com")
    await make_user("snoop@example.com")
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

    tools = {t.__name__: t for t in copilot.tools_for(session, _current(alice))}
    # No tool can be pointed at another user.
    for t in tools.values():
        assert set(inspect.signature(t).parameters) <= {"financial_year", "key", "inputs"}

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


# ---- Admin usage ----------------------------------------------------------------------------


async def test_usage_report_is_admin_only_and_tenant_scoped(
    client: AsyncClient,
    session: AsyncSession,
    make_user,  # type: ignore[no-untyped-def]
) -> None:
    user = await make_user("u@example.com")
    await make_user("admin@example.com", role=Role.TENANT_ADMIN)
    session.add_all(
        [
            AIUsage(
                user_id=user.id,
                tenant_id=user.tenant_id,
                purpose="copilot",
                model="m",
                input_tokens=100,
                output_tokens=50,
                cost_usd="0.001",
                latency_ms=5,
                ok=True,
            ),
            AIUsage(
                user_id=user.id,
                tenant_id=user.tenant_id,
                purpose="insights",
                model="m",
                input_tokens=10,
                output_tokens=0,
                cost_usd="0",
                latency_ms=5,
                ok=False,
                error_code="run_failed",
            ),
        ]
    )
    await session.flush()

    assert (
        await client.get("/api/v1/admin/ai/usage", headers=auth(await login(client, "u@example.com")))
    ).status_code == 403
    r = await client.get("/api/v1/admin/ai/usage", headers=auth(await login(client, "admin@example.com")))
    assert r.status_code == 200, r.text
    u = r.json()
    assert (u["total"]["calls"], u["total"]["failed"], u["total"]["input_tokens"]) == (2, 1, 110)
    assert [p["key"] for p in u["by_purpose"]] == ["copilot", "insights"]
    assert len(u["by_day"]) == 1
