"""Explain this (C1): figures are loaded or recomputed on the server, the model only narrates them, and an
explanation is reused free until the figures change. The model is mocked through LiteLLM."""

from datetime import timedelta
from decimal import Decimal

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AIUsage, AuditLog, NetWorthSnapshot, User
from app.modules.wealth.application.common import today
from tests.helpers import auth, fund, login
from tests.integration.ai.conftest import Mock

REPLY = {
    "summary": "Your goal needs ₹10 lakh and you've saved ₹2 lakh.",
    "steps": ["You add ₹5,000 a month."],
    "caveats": [],
}
GOAL = {
    "goal_type": "car",
    "name": "New car",
    "target_amount": "1000000",
    "current_amount": "200000",
    "monthly_contribution": "5000",
    "target_date": "2030-01-01",
}


async def _member(client: AsyncClient, session: AsyncSession, make_user, email: str) -> tuple[User, dict]:  # type: ignore[no-untyped-def]
    user = await make_user(email)
    await fund(session, user, 10)
    return user, auth(await login(client, email))


async def _usage(session: AsyncSession, user: User) -> list[AIUsage]:
    return list((await session.scalars(select(AIUsage).where(AIUsage.user_id == user.id))).all())


async def test_explain_requires_auth_and_ai(client: AsyncClient, make_user) -> None:  # type: ignore[no-untyped-def]
    assert (await client.post("/api/v1/ai/explain", json={"kind": "net_worth"})).status_code == 401
    await make_user("off@example.com")
    h = auth(await login(client, "off@example.com"))
    r = await client.post("/api/v1/ai/explain", headers=h, json={"kind": "net_worth"})
    assert (r.status_code, r.json()["error"]["code"]) == (503, "ai_unavailable")


async def test_goal_explanation_is_charged_once_and_reused_until_the_goal_changes(
    client: AsyncClient,
    session: AsyncSession,
    make_user,  # type: ignore[no-untyped-def]
    ai_on: Mock,
) -> None:
    user, h = await _member(client, session, make_user, "goal@example.com")
    gid = (await client.post("/api/v1/goals", headers=h, json=GOAL)).json()["id"]
    ai_on(REPLY)

    r = await client.post("/api/v1/ai/explain", headers=h, json={"kind": "goal", "id": gid})
    assert r.status_code == 200, r.text
    out = r.json()
    assert (out["feature"], out["title"], out["cached"], out["charged_inr"]) == (
        "explain.goal",
        "New car",
        False,
        "1.00",
    )
    assert out["unverified"] == [] and out["usage_id"] and "isn't investment" in out["disclaimer"]
    drivers = {d["label"]: d for d in out["drivers"]}
    assert drivers["Target"]["value"] == "1000000.00" and drivers["Target"]["kind"] == "inr"
    assert drivers["Target date"] == {"label": "Target date", "value": "2030-01-01", "kind": "date"}
    assert [(u.feature, u.charge_inr) for u in await _usage(session, user)] == [("explain.goal", Decimal(1))]
    log = await session.scalar(select(AuditLog).where(AuditLog.action == "ai.explained"))
    assert log is not None and log.entity_type == "goal"
    assert log.data == {"feature": "explain.goal", "unverified": 0}

    # Same figures: the kept explanation comes back free, with no model call.
    again = (await client.post("/api/v1/ai/explain", headers=h, json={"kind": "goal", "id": gid})).json()
    assert (again["cached"], again["charged_inr"], again["summary"]) == (True, "0", out["summary"])
    assert again["usage_id"] == out["usage_id"]
    assert len(await _usage(session, user)) == 1

    # The goal changes: a new explanation, charged again.
    await client.patch(f"/api/v1/goals/{gid}", headers=h, json={"monthly_contribution": "8000"})
    ai_on({**REPLY, "steps": ["You add ₹8,000 a month."]})
    fresh = (await client.post("/api/v1/ai/explain", headers=h, json={"kind": "goal", "id": gid})).json()
    assert (fresh["cached"], fresh["charged_inr"], fresh["steps"]) == (
        False,
        "1.00",
        ["You add ₹8,000 a month."],
    )
    assert len(await _usage(session, user)) == 2


async def test_figures_the_subject_doesnt_have_are_flagged(
    client: AsyncClient,
    session: AsyncSession,
    make_user,  # type: ignore[no-untyped-def]
    ai_on: Mock,
) -> None:
    _, h = await _member(client, session, make_user, "flag@example.com")
    gid = (await client.post("/api/v1/goals", headers=h, json=GOAL)).json()["id"]
    ai_on({**REPLY, "steps": ["You'll have ₹31,41,592 by then."]})
    out = (await client.post("/api/v1/ai/explain", headers=h, json={"kind": "goal", "id": gid})).json()
    assert out["unverified"] == ["31,41,592"]


async def test_another_persons_goal_and_bad_subjects_are_refused(
    client: AsyncClient,
    session: AsyncSession,
    make_user,  # type: ignore[no-untyped-def]
    ai_on: Mock,
) -> None:
    owner, oh = await _member(client, session, make_user, "owner@example.com")
    snoop, h = await _member(client, session, make_user, "snoop@example.com")
    gid = (await client.post("/api/v1/goals", headers=oh, json=GOAL)).json()["id"]
    ai_on(REPLY)

    for body, code in (
        ({"kind": "goal", "id": gid}, 404),
        ({"kind": "goal", "id": "not-a-uuid"}, 404),
        ({"kind": "calculator", "id": "no-such-calculator"}, 404),
        ({"kind": "calculator", "id": "sip", "inputs": {"years": -1}}, 422),
        ({"kind": "goal"}, 422),
        ({"kind": "net_worth", "inputs": {"a": 1}}, 422),
        ({"kind": "net_worth", "user_id": str(owner.id)}, 422),
        ({"kind": "loans"}, 422),
    ):
        r = await client.post("/api/v1/ai/explain", headers=h, json=body)
        assert r.status_code == code, (body, r.text)
    # Nothing reached the model, so nothing was charged.
    assert await _usage(session, snoop) == []


async def test_net_worth_is_explained_against_an_earlier_month(
    client: AsyncClient,
    session: AsyncSession,
    make_user,  # type: ignore[no-untyped-def]
    ai_on: Mock,
) -> None:
    user, h = await _member(client, session, make_user, "nw@example.com")
    session.add(
        NetWorthSnapshot(
            user_id=user.id,
            tenant_id=user.tenant_id,
            as_of=today() - timedelta(days=40),
            assets=Decimal(500000),
            liabilities=Decimal(100000),
            net_worth=Decimal(400000),
        )
    )
    await session.flush()
    item = {"category": "cash", "name": "Savings account", "amount": "900000"}
    assert (await client.post("/api/v1/net-worth/items", headers=h, json=item)).status_code == 201
    ai_on({"summary": "Your net worth rose by ₹5 lakh.", "steps": ["You own ₹4 lakh more."], "caveats": []})

    out = (await client.post("/api/v1/ai/explain", headers=h, json={"kind": "net_worth"})).json()
    d = {x["label"]: Decimal(x["value"]) for x in out["drivers"] if x["kind"] == "inr"}
    assert d["Change in net worth"] == Decimal(500000)
    assert d["Change in what you own"] - d["Change in what you owe"] == d["Change in net worth"]
    # "rose by 5 lakh" is the change; "4 lakh more" is in what you own; both trace to the drivers.
    assert out["unverified"] == []


@pytest.mark.parametrize(
    "body",
    [
        {"kind": "net_worth"},
        {"kind": "portfolio"},
        {"kind": "insurance"},
        {"kind": "tax"},
        {"kind": "calculator", "id": "sip", "inputs": {"monthly_investment": 10000, "years": 10}},
    ],
    ids=lambda b: b["kind"],
)
async def test_every_subject_can_be_explained(
    client: AsyncClient,
    session: AsyncSession,
    make_user,  # type: ignore[no-untyped-def]
    ai_on: Mock,
    body: dict,
) -> None:
    user, h = await _member(client, session, make_user, "all@example.com")
    ai_on({"summary": "Here's what this shows.", "steps": [], "caveats": []})
    r = await client.post("/api/v1/ai/explain", headers=h, json=body)
    assert r.status_code == 200, r.text
    assert r.json()["feature"] == f"explain.{body['kind']}" and r.json()["drivers"]
    n = await session.scalar(select(func.count()).select_from(AIUsage).where(AIUsage.user_id == user.id))
    assert n == 1
