"""Confirmed proposals (C6): the copilot drafts changes, nothing is written until the person confirms, and a
confirmed change goes through the module's own service. The mocked model can't call tools, so `planned`
calls the propose tools the way the model would before the (mocked) answer comes back."""

import json
import uuid
from datetime import timedelta
from decimal import Decimal
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AIEvent, AIProposal, AuditLog, User
from app.modules.ai.application import copilot
from app.modules.ai.application.proposals import Draft
from app.modules.ai.infrastructure import gateway
from app.modules.tax_planner.application.service import today as tax_today
from app.modules.tax_planner.domain.rules import current_year
from app.platform.deps import as_current
from tests.helpers import auth, fund, login
from tests.integration.ai.conftest import Mock

Planned = list[tuple[str, dict[str, Any]]]
GOAL = {
    "goal_type": "car",
    "name": "New car",
    "target_amount": "1000000",
    "current_amount": "200000",
    "monthly_contribution": "5000",
    "target_date": "2030-01-01",
}
ANSWER = {"answer": "I've drafted that for you to confirm.", "follow_ups": []}


@pytest.fixture
def planned(monkeypatch: pytest.MonkeyPatch) -> Planned:
    calls: Planned = []
    real = gateway.run

    async def run(session: AsyncSession, user: Any, feature: Any, a: Any, message: Any) -> Any:
        tools = {t.__name__: t for t in a.tools}
        for name, args in calls:
            assert "proposed" in json.loads(await tools[name](**args)), name
        return await real(session, user, feature, a, message)

    monkeypatch.setattr(gateway, "run", run)
    return calls


async def _member(client: AsyncClient, session: AsyncSession, make_user, email: str) -> tuple[User, dict]:  # type: ignore[no-untyped-def]
    user = await make_user(email)
    await fund(session, user, 50)
    return user, auth(await login(client, email))


async def _ask(client: AsyncClient, h: dict) -> dict[str, Any]:
    r = await client.post("/api/v1/ai/copilot", headers=h, json={"message": "Set this up for me"})
    assert r.status_code == 200, r.text
    out: dict[str, Any] = r.json()
    return out


async def test_proposals_wait_for_the_person_and_go_through_the_module(
    client: AsyncClient,
    session: AsyncSession,
    make_user,  # type: ignore[no-untyped-def]
    ai_on: Mock,
    planned: Planned,
) -> None:
    user, h = await _member(client, session, make_user, "plan@example.com")
    _, snoop = await _member(client, session, make_user, "snoop@example.com")
    gid = (await client.post("/api/v1/goals", headers=h, json=GOAL)).json()["id"]
    code = current_year(tax_today()).code
    planned += [
        ("propose_goal_change", {"goal_id": gid, "monthly_contribution": 8000}),
        (
            "propose_new_goal",
            {
                "goal_type": "travel",
                "name": "Europe trip",
                "target_amount": 400000,
                "target_date": "2028-05-01",
            },
        ),
        ("propose_tax_plan", {"regime": "old", "changes": {"sec_80c": 150000}}),
    ]
    ai_on(ANSWER)

    out = await _ask(client, h)
    props = out["answer"]["proposals"]
    assert [(p["kind"], p["status"], p["link"]) for p in props] == [
        ("goal.update", "pending", "/goals"),
        ("goal.create", "pending", "/goals"),
        ("tax_plan.save", "pending", "/tax"),
    ]
    assert out["answer"]["tools"] == []  # the mock called them outside the model's record
    change = props[0]["changes"]
    assert [(c["field"], Decimal(c["before"]), Decimal(c["after"])) for c in change] == [
        ("monthly_contribution", Decimal(5000), Decimal(8000))
    ]
    assert props[0]["title"] == "Change New car"
    assert {c["field"] for c in props[2]["changes"]} == {"regime", "sec_80c"}
    # Nothing has changed yet.
    assert (await client.get(f"/api/v1/goals/{gid}", headers=h)).json()["monthly_contribution"] == "5000.00"
    assert len((await client.get("/api/v1/goals", headers=h)).json()) == 1

    # The conversation shows them too.
    detail = (await client.get(f"/api/v1/ai/conversations/{out['conversation']['id']}", headers=h)).json()
    assert [len(m["proposals"]) for m in detail["messages"]] == [0, 3]

    # Someone else can't act on them.
    for p in props:
        r = await client.post(f"/api/v1/ai/proposals/{p['id']}/confirm", headers=snoop)
        assert r.status_code == 404
    assert (await client.post(f"/api/v1/ai/proposals/{uuid.uuid4()}/reject", headers=h)).status_code == 404

    r = await client.post(f"/api/v1/ai/proposals/{props[0]['id']}/confirm", headers=h)
    assert r.status_code == 200, r.text
    assert (r.json()["status"], r.json()["result_id"]) == ("accepted", gid)
    assert (await client.get(f"/api/v1/goals/{gid}", headers=h)).json()["monthly_contribution"] == "8000.00"
    r = await client.post(f"/api/v1/ai/proposals/{props[0]['id']}/confirm", headers=h)
    assert (r.status_code, r.json()["error"]["message"]) == (409, "This suggestion was already accepted.")

    r = await client.post(f"/api/v1/ai/proposals/{props[1]['id']}/confirm", headers=h)
    new_id = r.json()["result_id"]
    goals = {g["id"]: g for g in (await client.get("/api/v1/goals", headers=h)).json()}
    assert goals[new_id]["name"] == "Europe trip" and goals[new_id]["target_amount"] == "400000.00"

    r = await client.post(f"/api/v1/ai/proposals/{props[2]['id']}/reject", headers=h)
    assert r.json()["status"] == "rejected"
    assert (await client.post(f"/api/v1/ai/proposals/{props[2]['id']}/confirm", headers=h)).status_code == 409
    assert (await client.get(f"/api/v1/tax/plans/{code}", headers=h)).json()["saved"] is False

    # Audit: the proposal says the AI suggested it; the module's own entry records the change.
    logs = (await session.scalars(select(AuditLog).where(AuditLog.action.like("ai.proposal.%")))).all()
    assert sorted((a.action, a.data["kind"], a.data["source"]) for a in logs) == [
        ("ai.proposal.confirmed", "goal.create", "ai"),
        ("ai.proposal.confirmed", "goal.update", "ai"),
        ("ai.proposal.rejected", "tax_plan.save", "ai"),
    ]
    assert await session.scalar(select(AuditLog).where(AuditLog.action == "goal.updated")) is not None
    answered = await session.scalar(select(AuditLog).where(AuditLog.action == "ai.copilot.answered"))
    assert answered is not None and answered.data["proposals"] == [
        "goal.update",
        "goal.create",
        "tax_plan.save",
    ]
    events = (await session.scalars(select(AIEvent).where(AIEvent.user_id == user.id))).all()
    assert sorted((e.feature, e.event) for e in events) == [
        ("copilot.chat", "accepted"),
        ("copilot.chat", "accepted"),
        ("copilot.chat", "rejected"),
    ]


async def test_tax_plan_proposal_applies_on_top_of_the_plan(
    client: AsyncClient,
    session: AsyncSession,
    make_user,  # type: ignore[no-untyped-def]
    ai_on: Mock,
    planned: Planned,
) -> None:
    _, h = await _member(client, session, make_user, "tax@example.com")
    code = current_year(tax_today()).code
    r = await client.put(
        f"/api/v1/tax/plans/{code}", headers=h, json={"regime": "new", "inputs": {"salary": "1800000"}}
    )
    assert r.status_code == 200, r.text
    planned.append(("propose_tax_plan", {"regime": "old", "changes": {"sec_80c": 150000}}))
    ai_on(ANSWER)
    pid = (await _ask(client, h))["answer"]["proposals"][0]["id"]

    assert (await client.post(f"/api/v1/ai/proposals/{pid}/confirm", headers=h)).status_code == 200
    plan = (await client.get(f"/api/v1/tax/plans/{code}", headers=h)).json()
    assert plan["regime"] == "old"
    assert (Decimal(plan["inputs"]["salary"]), Decimal(plan["inputs"]["sec_80c"])) == (1800000, 150000)


async def test_a_record_changed_since_the_suggestion_is_not_overwritten(
    client: AsyncClient,
    session: AsyncSession,
    make_user,  # type: ignore[no-untyped-def]
    ai_on: Mock,
    planned: Planned,
) -> None:
    _, h = await _member(client, session, make_user, "stale@example.com")
    gid = (await client.post("/api/v1/goals", headers=h, json=GOAL)).json()["id"]
    planned.append(("propose_goal_change", {"goal_id": gid, "monthly_contribution": 8000}))
    ai_on(ANSWER)
    pid = (await _ask(client, h))["answer"]["proposals"][0]["id"]

    await client.patch(f"/api/v1/goals/{gid}", headers=h, json={"monthly_contribution": "6000"})
    r = await client.post(f"/api/v1/ai/proposals/{pid}/confirm", headers=h)
    assert r.status_code == 409 and "changed since" in r.json()["error"]["message"]
    assert (await client.get(f"/api/v1/goals/{gid}", headers=h)).json()["monthly_contribution"] == "6000.00"
    row = await session.get(AIProposal, uuid.UUID(pid))
    assert row is not None and row.status == "stale"


async def test_old_suggestions_expire(
    client: AsyncClient,
    session: AsyncSession,
    make_user,  # type: ignore[no-untyped-def]
    ai_on: Mock,
    planned: Planned,
) -> None:
    _, h = await _member(client, session, make_user, "old@example.com")
    planned.append(("propose_new_net_worth_item", {"category": "cash", "name": "Wallet", "amount": 5000}))
    ai_on(ANSWER)
    pid = uuid.UUID((await _ask(client, h))["answer"]["proposals"][0]["id"])
    await session.execute(
        update(AIProposal)
        .where(AIProposal.id == pid)
        .values(created_at=AIProposal.created_at - timedelta(days=8))
    )
    r = await client.post(f"/api/v1/ai/proposals/{pid}/confirm", headers=h)
    assert r.status_code == 409 and "expired" in r.json()["error"]["message"]
    assert (await client.get("/api/v1/net-worth", headers=h)).json()["items"] == []


async def test_propose_tools_report_problems_to_the_model(
    client: AsyncClient,
    session: AsyncSession,
    make_user,  # type: ignore[no-untyped-def]
) -> None:
    user, h = await _member(client, session, make_user, "tools@example.com")
    _, other = await _member(client, session, make_user, "other@example.com")
    mine = (await client.post("/api/v1/goals", headers=h, json=GOAL)).json()["id"]
    theirs = (await client.post("/api/v1/goals", headers=other, json=GOAL)).json()["id"]
    drafts: list[Draft] = []
    t = {f.__name__: f for f in copilot.tools_for(session, await as_current(session, user), drafts)}

    async def call(tool: str, **kw: Any) -> dict[str, Any]:
        out: dict[str, Any] = json.loads(await t[tool](**kw))
        return out

    assert (await call("propose_goal_change", goal_id=theirs, target_amount=1))["error"] == "Goal not found"
    assert (await call("propose_goal_change", goal_id="nope", target_amount=1))["error"] == "Goal not found"
    assert "already" in (await call("propose_goal_change", goal_id=mine, monthly_contribution=5000))["error"]
    assert "future" in (await call("propose_goal_change", goal_id=mine, target_date="2020-01-01"))["error"]
    assert (await call("propose_goal_change", goal_id=mine))["error"] == "Nothing to change"
    bad = await call(
        "propose_new_goal", goal_type="yacht", name="x", target_amount=1, target_date="2030-01-01"
    )
    assert bad["error"] == "invalid values" and bad["problems"][0].startswith("goal_type")
    assert (await call("propose_saved_plan", calculator="sip", name="SIP", inputs={"years": -1}))["problems"]
    assert "Unknown tax inputs" in (await call("propose_tax_plan", changes={"bribes": 1}))["error"]
    assert drafts == []

    for amount in (6000, 7000, 8000):
        assert "proposed" in await call("propose_goal_change", goal_id=mine, monthly_contribution=amount)
    assert (
        "At most 3" in (await call("propose_goal_change", goal_id=mine, monthly_contribution=9000))["error"]
    )
    assert len(drafts) == 3
    # Drafting wrote nothing.
    assert (await session.scalars(select(AIProposal))).all() == []
