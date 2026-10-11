"""The weekly digest (C5): written only from the nudges, free, and the rule text when AI can't be used."""

from decimal import Decimal

from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AIUsage, AuditLog, Notification, User
from app.modules.ai.application import digest
from app.platform.deps import as_current
from tests.helpers import auth, fund, login
from tests.integration.ai.conftest import Mock

GOAL = {
    "goal_type": "car",
    "name": "New car",
    "target_amount": "1000000",
    "current_amount": "200000",
    "monthly_contribution": "5000",
    "target_date": "2030-01-01",
}

HEALTH = {
    "policy_type": "health",
    "insurer": "Star",
    "sum_insured": "10000000",
    "annual_premium": "30000",
    "start_date": "2026-01-01",
}


async def _member(
    client: AsyncClient, session: AsyncSession, make_user, goal: bool = True
) -> tuple[User, dict]:  # type: ignore[no-untyped-def]
    user = await make_user("week@example.com")
    await fund(session, user, 10)
    h = auth(await login(client, "week@example.com"))
    # Ample health cover, so the only nudge is the goal's (if any).
    assert (await client.post("/api/v1/insurance/policies", headers=h, json=HEALTH)).status_code == 201
    if goal:
        assert (await client.post("/api/v1/goals", headers=h, json=GOAL)).status_code == 201
    return user, h


async def _audit(session: AsyncSession) -> AuditLog:
    log = await session.scalar(select(AuditLog).where(AuditLog.action == "ai.digest.generated"))
    assert log is not None
    return log


async def test_with_ai_off_the_rule_text_goes_out_once_a_week(
    client: AsyncClient,
    session: AsyncSession,
    make_user,  # type: ignore[no-untyped-def]
) -> None:
    user, h = await _member(client, session, make_user)
    row = await digest.write(session, await as_current(session, user))
    assert row is not None and row.source == "rules" and row.area == "digest"
    assert row.body == "Worth a look: New car is off track."
    assert (await _audit(session)).data == {"source": "rules", "nudges": 1, "dropped": False}

    again = await digest.write(session, await as_current(session, user))
    assert again is not None and again.id == row.id
    inbox = (await client.get("/api/v1/inbox", headers=h)).json()
    assert [i["area"] for i in inbox["items"]].count("digest") == 1


async def test_nothing_to_report_writes_nothing(
    client: AsyncClient,
    session: AsyncSession,
    make_user,  # type: ignore[no-untyped-def]
) -> None:
    user, _ = await _member(client, session, make_user, goal=False)
    assert await digest.write(session, await as_current(session, user)) is None


async def test_ai_digest_is_free_and_rateable(
    client: AsyncClient,
    session: AsyncSession,
    make_user,  # type: ignore[no-untyped-def]
    ai_on: Mock,
) -> None:
    user, h = await _member(client, session, make_user)
    ai_on({"headline": "One goal needs a look", "summary": "Your car goal is behind at ₹5,000 a month."})
    row = await digest.write(session, await as_current(session, user))
    assert row is not None and row.source == "ai" and row.title == "One goal needs a look"
    usage = await session.get(AIUsage, row.usage_id)
    assert usage is not None and usage.feature == "digest.weekly" and usage.charge_inr == Decimal(0)
    assert usage.purpose == "proactive"

    item = next(
        i for i in (await client.get("/api/v1/inbox", headers=h)).json()["items"] if i["area"] == "digest"
    )
    assert item["source"] == "ai" and item["usage_id"] == str(usage.id)
    r = await client.post(
        "/api/v1/ai/events",
        headers=h,
        json={"feature": "digest.weekly", "event": "helpful", "ref_id": item["usage_id"]},
    )
    assert r.status_code in (200, 204), r.text


async def test_an_invented_figure_sends_the_rule_text(
    client: AsyncClient,
    session: AsyncSession,
    make_user,  # type: ignore[no-untyped-def]
    ai_on: Mock,
) -> None:
    user, _ = await _member(client, session, make_user)
    ai_on({"headline": "Good week", "summary": "Put ₹98,765 into your car goal."})
    row = await digest.write(session, await as_current(session, user))
    assert row is not None and row.source == "rules" and row.usage_id is None
    assert "98,765" not in row.body
    assert (await _audit(session)).data["dropped"] is True
    stored = await session.scalars(select(Notification).where(Notification.user_id == user.id))
    assert all("98,765" not in n.body for n in stored)
