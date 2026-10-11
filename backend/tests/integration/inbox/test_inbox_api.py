"""The inbox (C5): nudges follow the person's figures, belong to them alone, and work with AI off."""

from datetime import timedelta
from decimal import Decimal

from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AuditLog
from app.modules.wealth.application.common import today
from tests.helpers import auth, login

GOAL = {
    "goal_type": "car",
    "name": "New car",
    "target_amount": "1000000",
    "current_amount": "200000",
    "monthly_contribution": "5000",
    "target_date": "2030-01-01",
}


async def _inbox(client: AsyncClient, h: dict) -> dict:
    r = await client.get("/api/v1/inbox", headers=h)
    assert r.status_code == 200, r.text
    out: dict = r.json()
    return out


def _by_area(inbox: dict, area: str) -> list[dict]:
    return [i for i in inbox["items"] if i["area"] == area]


async def test_inbox_needs_sign_in(client: AsyncClient) -> None:
    assert (await client.get("/api/v1/inbox")).status_code == 401


async def test_an_off_track_goal_is_nudged_until_it_is_fixed(client: AsyncClient, make_user) -> None:  # type: ignore[no-untyped-def]
    await make_user("goal@example.com")
    h = auth(await login(client, "goal@example.com"))
    goal = (await client.post("/api/v1/goals", headers=h, json=GOAL)).json()

    inbox = await _inbox(client, h)
    (n,) = _by_area(inbox, "goals")
    assert n["title"] == "New car is off track" and n["tone"] == "watch" and not n["read"]
    assert n["subject"] == {"kind": "goal", "id": goal["id"]}
    assert n["fix"] and "New car" not in n["fix"]
    assert n["source"] == "rules" and inbox["unread"] >= 1 and inbox["weekly_digest"] is False

    # Raising the SIP to what Python says is needed clears it on the next look.
    fix = {"monthly_contribution": str(Decimal(goal["required_monthly"]) + 100)}
    assert (await client.patch(f"/api/v1/goals/{goal['id']}", headers=h, json=fix)).status_code == 200
    assert _by_area(await _inbox(client, h), "goals") == []

    # Slipping back makes it new again: unread, even though the old one had been read.
    assert (await client.post(f"/api/v1/inbox/{n['id']}/read", headers=h)).status_code == 204
    await client.patch(f"/api/v1/goals/{goal['id']}", headers=h, json={"monthly_contribution": "5000"})
    (again,) = _by_area(await _inbox(client, h), "goals")
    assert again["id"] == n["id"] and not again["read"]


async def test_read_dismiss_and_isolation(client: AsyncClient, session: AsyncSession, make_user) -> None:  # type: ignore[no-untyped-def]
    await make_user("owner@example.com")
    await make_user("other@example.com")
    h = auth(await login(client, "owner@example.com"))
    other = auth(await login(client, "other@example.com"))
    await client.post("/api/v1/goals", headers=h, json=GOAL)
    ends = (today() + timedelta(days=10)).isoformat()
    policy = {
        "policy_type": "health",
        "insurer": "Star",
        "sum_insured": "500000",
        "annual_premium": "15000",
        "start_date": (today() - timedelta(days=355)).isoformat(),
        "end_date": ends,
    }
    assert (await client.post("/api/v1/insurance/policies", headers=h, json=policy)).status_code == 201

    inbox = await _inbox(client, h)
    renewal = next(i for i in inbox["items"] if i["title"].startswith("Your Star health policy"))
    assert renewal["tone"] == "act" and renewal["fix"] is None
    assert inbox["items"][0] == renewal  # what needs action comes first
    goal = _by_area(inbox, "goals")[0]

    # Someone else can't see, read or dismiss them.
    assert _by_area(await _inbox(client, other), "goals") == []
    for action in ("read", "dismiss"):
        r = await client.post(f"/api/v1/inbox/{goal['id']}/{action}", headers=other)
        assert r.status_code == 404

    assert (await client.post(f"/api/v1/inbox/{goal['id']}/read", headers=h)).status_code == 204
    after = await _inbox(client, h)
    assert next(i for i in after["items"] if i["id"] == goal["id"])["read"]
    assert after["unread"] == inbox["unread"] - 1

    assert (await client.post(f"/api/v1/inbox/{goal['id']}/dismiss", headers=h)).status_code == 204
    after = await _inbox(client, h)
    assert goal["id"] not in {i["id"] for i in after["items"]}  # stays gone while the goal is still off track
    log = await session.scalar(select(AuditLog).where(AuditLog.action == "inbox.dismissed"))
    assert log is not None and log.data["key"].startswith("goal:")

    assert (await client.post("/api/v1/inbox/read-all", headers=h)).status_code == 204
    assert (await _inbox(client, h))["unread"] == 0


async def test_digest_opt_in_is_audited(client: AsyncClient, session: AsyncSession, make_user) -> None:  # type: ignore[no-untyped-def]
    await make_user("digest@example.com")
    h = auth(await login(client, "digest@example.com"))
    r = await client.put("/api/v1/inbox/settings", headers=h, json={"weekly_digest": True})
    assert r.status_code == 200 and r.json() == {"weekly_digest": True}
    assert (await _inbox(client, h))["weekly_digest"] is True
    # Unchanged settings aren't audited twice.
    await client.put("/api/v1/inbox/settings", headers=h, json={"weekly_digest": True})
    logs = (await session.scalars(select(AuditLog).where(AuditLog.action == "inbox.settings_changed"))).all()
    assert [entry.data for entry in logs] == [{"weekly_digest": True}]
    bad = await client.put("/api/v1/inbox/settings", headers=h, json={"weekly_digest": True, "email": "x"})
    assert bad.status_code == 422
