"""AI access tiers, pay-per-use charging, platform limits, outcome events and the operations report. The
model is mocked through LiteLLM's mock_response (the ai_on fixture in conftest.py)."""

import uuid
from decimal import Decimal

from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AIEvent, AIUsage, AuditLog, Wallet, WalletEntry
from app.modules.ai.application import metering
from app.platform.deps import as_current
from app.platform.rbac import Role
from tests.helpers import auth, fund, login, other_tenant
from tests.integration.ai.conftest import Mock

ACCESS = "/api/v1/ai/access"
ASK = "/api/v1/ai/copilot"
EVENTS = "/api/v1/ai/events"
SETTINGS = "/api/v1/admin/ai/settings"
OPS = "/api/v1/admin/ai/operations"
ANSWER = {"answer": "Build an emergency fund first.", "follow_ups": []}


def _feature(access: dict, key: str) -> dict:  # type: ignore[type-arg]
    return next(f for f in access["features"] if f["key"] == key)


async def test_members_pay_per_answer_and_admins_never_do(
    client: AsyncClient,
    session: AsyncSession,
    make_user,  # type: ignore[no-untyped-def]
    ai_on: Mock,
) -> None:
    member = await make_user("m@example.com")
    await make_user("ta@example.com", Role.TENANT_ADMIN)
    h = auth(await login(client, "m@example.com"))
    ta = auth(await login(client, "ta@example.com"))
    ai_on(ANSWER)

    # Registered, no money: the feature is listed but locked, with the reason and the price.
    access = (await client.get(ACCESS, headers=h)).json()
    chat = _feature(access, "copilot.chat")
    assert (chat["allowed"], chat["reason"], chat["price_inr"]) == (False, "top_up", "3.00")
    assert chat["message"].startswith("Add money")
    assert {f["audience"] for f in access["features"]} == {"user"}  # admin features aren't listed
    r = await client.post(ASK, headers=h, json={"message": "What next?"})
    assert (r.status_code, r.json()["error"]["code"]) == (402, "ai_top_up")
    assert await session.scalar(select(func.count()).select_from(AIUsage)) == 0
    blocked = await session.scalar(select(AIEvent).where(AIEvent.event == "blocked"))
    assert blocked is not None and blocked.reason == "top_up"

    # With a balance: each kept answer takes the price from the wallet.
    await fund(session, member, 5)
    r = await client.post(ASK, headers=h, json={"message": "What next?"})
    assert r.status_code == 200, r.text
    assert r.json()["charged_inr"] == "3.00"
    wallet = await session.scalar(select(Wallet).where(Wallet.user_id == member.id))
    assert wallet is not None and wallet.balance == Decimal(2)
    entry = await session.scalar(select(WalletEntry).where(WalletEntry.kind == "ai_usage"))
    assert entry is not None and entry.description == "AI: Copilot answer"
    assert (await client.post(ASK, headers=h, json={"message": "Again?"})).status_code == 402

    # Admins: unmetered, and they see the admin features their role allows.
    access = (await client.get(ACCESS, headers=ta)).json()
    assert all(f["allowed"] and f["price_inr"] == "0" for f in access["features"])
    assert "admin.blog.draft" in {f["key"] for f in access["features"]}
    r = await client.post(ASK, headers=ta, json={"message": "What next?"})
    assert (r.status_code, r.json()["charged_inr"]) == (200, "0")


async def test_failed_calls_are_free(
    client: AsyncClient,
    session: AsyncSession,
    make_user,  # type: ignore[no-untyped-def]
    ai_on: Mock,
) -> None:
    member = await make_user("m@example.com")
    await fund(session, member, 10)
    ai_on("litellm.RateLimitError")
    r = await client.post(ASK, headers=auth(await login(client, "m@example.com")), json={"message": "Hi"})
    assert (r.status_code, r.json()["error"]["code"]) == (503, "ai_unavailable")
    usage = await session.scalar(select(AIUsage))
    assert usage is not None and not usage.ok and usage.charge_inr == 0
    assert await session.scalar(select(func.count()).select_from(WalletEntry)) == 1  # just the top-up


async def test_a_balance_spent_elsewhere_is_not_overdrawn(
    session: AsyncSession,
    make_user,  # type: ignore[no-untyped-def]
) -> None:
    member = await make_user("m@example.com")
    await fund(session, member, 1)
    user = await as_current(session, member)
    usage = AIUsage(
        id=uuid.uuid4(),
        user_id=member.id,
        tenant_id=member.tenant_id,
        feature="copilot.chat",
        purpose="ask",
        model="m",
        ok=True,
        charge_inr=Decimal(0),
    )
    session.add(usage)
    await metering.charge(session, user, usage, Decimal(3))
    assert usage.charge_inr == 0
    assert await session.scalar(select(func.count()).select_from(WalletEntry)) == 1


async def test_platform_controls_apply_to_everyone_and_only_the_super_admin_sets_them(
    client: AsyncClient,
    session: AsyncSession,
    make_user,  # type: ignore[no-untyped-def]
    ai_on: Mock,
) -> None:
    await make_user("root@example.com", Role.SUPER_ADMIN)
    await make_user("ta@example.com", Role.TENANT_ADMIN)
    root = auth(await login(client, "root@example.com"))
    ta = auth(await login(client, "ta@example.com"))
    ai_on(ANSWER)
    on = {"enabled": True, "monthly_budget_usd": "20", "user_daily_limit": 50}

    settings = (await client.get(SETTINGS, headers=ta)).json()
    assert (settings["enabled"], settings["configured"], settings["user_daily_limit"]) == (True, True, 50)
    assert (await client.put(SETTINGS, headers=ta, json=on)).status_code == 403
    assert (await client.put(f"{SETTINGS}x", headers=ta, json=on)).status_code == 404

    # Kill switch.
    assert (await client.put(SETTINGS, headers=root, json={**on, "enabled": False})).status_code == 200
    r = await client.post(ASK, headers=ta, json={"message": "Hi"})
    assert (r.status_code, r.json()["error"]["code"]) == (503, "ai_unavailable")

    # Daily limit per person, admins included.
    await client.put(SETTINGS, headers=root, json={**on, "user_daily_limit": 1})
    assert (await client.post(ASK, headers=ta, json={"message": "Hi"})).status_code == 200
    r = await client.post(ASK, headers=ta, json={"message": "Hi"})
    assert (r.status_code, r.json()["error"]["code"]) == (429, "ai_daily_limit")

    # Monthly budget across the platform.
    await client.put(SETTINGS, headers=root, json={**on, "monthly_budget_usd": "0.00"})
    r = await client.post(ASK, headers=root, json={"message": "Hi"})
    assert (r.status_code, r.json()["error"]["code"]) == (503, "ai_budget")

    # One feature off, and a new price.
    await client.put(SETTINGS, headers=root, json=on)
    feature = "/api/v1/admin/ai/features/copilot.chat"
    assert (
        await client.put(feature, headers=ta, json={"enabled": False, "price_inr": "4"})
    ).status_code == 403
    r = await client.put(feature, headers=root, json={"enabled": False, "price_inr": "4.50"})
    assert r.status_code == 200, r.text
    assert (r.json()["enabled"], r.json()["price_inr"]) == (False, "4.50")
    r = await client.post(ASK, headers=root, json={"message": "Hi"})
    assert (r.status_code, r.json()["error"]["code"]) == (503, "ai_feature_off")
    assert (
        await client.put(
            "/api/v1/admin/ai/features/nope", headers=root, json={"enabled": True, "price_inr": "1"}
        )
    ).status_code == 404
    await make_user("m@example.com")
    member = (await client.get(ACCESS, headers=auth(await login(client, "m@example.com")))).json()
    assert _feature(member, "copilot.chat")["price_inr"] == "4.50"

    actions = (
        await session.scalars(select(AuditLog.action).where(AuditLog.action.like("ai.%.updated")))
    ).all()
    assert actions.count("ai.settings.updated") == 4 and actions.count("ai.feature.updated") == 1


async def test_events_and_the_operations_report(
    client: AsyncClient,
    session: AsyncSession,
    make_user,  # type: ignore[no-untyped-def]
    ai_on: Mock,
) -> None:
    member = await make_user("m@example.com")
    await fund(session, member, 100)
    await make_user("other@example.com")
    await make_user("ta@example.com", Role.TENANT_ADMIN)
    elsewhere = await other_tenant(session)
    await make_user("ta2@example.com", Role.TENANT_ADMIN, tenant_id=elsewhere.id)
    h = auth(await login(client, "m@example.com"))
    other = auth(await login(client, "other@example.com"))
    ai_on(ANSWER)

    seen = {"feature": "copilot.chat", "event": "exposed"}
    for _ in range(3):  # reloads count once a day
        assert (await client.post(EVENTS, headers=h, json=seen)).status_code == 204
    await client.post(EVENTS, headers=other, json=seen)
    usage_id = (await client.post(ASK, headers=h, json={"message": "Hi"})).json()["answer"]["usage_id"]

    rate = {"feature": "copilot.chat", "event": "helpful", "ref_id": usage_id}
    assert (await client.post(EVENTS, headers=other, json=rate)).status_code == 404  # not their answer
    assert (await client.post(EVENTS, headers=h, json={**rate, "ref_id": None})).status_code == 404
    assert (await client.post(EVENTS, headers=h, json={**rate, "feature": "nope"})).status_code == 404
    assert (await client.post(EVENTS, headers=h, json={**rate, "event": "loved"})).status_code == 422
    assert (await client.post(EVENTS, headers=h, json=rate)).status_code == 204
    assert (
        await session.scalar(select(func.count()).select_from(AIEvent).where(AIEvent.event == "exposed")) == 2
    )

    assert (await client.get(OPS, headers=h)).status_code == 403
    r = await client.get(OPS, headers=auth(await login(client, "ta@example.com")))
    assert r.status_code == 200, r.text
    ops = r.json()
    chat = next(f for f in ops["features"] if f["key"] == "copilot.chat")
    assert (chat["exposed_users"], chat["users"], chat["adoption"]) == (2, 1, 0.5)
    assert (chat["calls"], chat["failed"], chat["helpful"], chat["revenue_inr"]) == (1, 0, 1, "3.00")
    assert chat["p50_ms"] is not None and ops["revenue_inr"] == "3.00"
    assert {f["key"] for f in ops["features"]} >= {"admin.blog.draft", "admin.sales.ask"}

    # Another tenant's admin sees only their own tenant.
    ops = (await client.get(OPS, headers=auth(await login(client, "ta2@example.com")))).json()
    assert next(f for f in ops["features"] if f["key"] == "copilot.chat")["calls"] == 0
